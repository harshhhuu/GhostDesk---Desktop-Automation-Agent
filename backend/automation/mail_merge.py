"""Visible Gmail mail merge with explicit approval and a durable send journal."""
import asyncio
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlparse

from openpyxl import load_workbook
from backend.config import APP_DATA_DIR
from backend.utils import create_envelope
from .workflow_support import resolve_workbook_path

pending = {}


def requests_new_campaign(command):
    """Recognize an explicit resend instruction from the current user command only."""
    instruction = re.search(r'\bresend\s+as\s+(?:a\s+)?new\s+campaign\b', command, re.I)
    if not instruction:
        return False
    prefix = command[max(0, instruction.start() - 60):instruction.start()]
    return not re.search(r"\b(?:don't|do not|never|not|avoid)\b[^.!?\n]*$", prefix, re.I)


def filter_journal(journal, contacts, sender, campaign_id=None):
    eligible, skipped = [], []
    for contact in contacts:
        content = [sender, contact['email'].lower(), contact['subject'], contact['body']]
        if contact.get('attachment_hash'):
            content.append(contact['attachment_hash'])
        base_id = hashlib.sha256(json.dumps(content).encode()).hexdigest()
        contact['base_id'] = base_id
        contact['id'] = hashlib.sha256(f'{base_id}:{campaign_id}'.encode()).hexdigest() if campaign_id else base_id
        previous = journal.execute('SELECT status FROM deliveries WHERE id=?', (base_id,)).fetchone()
        current = journal.execute('SELECT status FROM deliveries WHERE id=?', (contact['id'],)).fetchone()
        # Resending confirmed sends is intentional; an unresolved send is still blocked.
        blocked = (previous and previous[0] in {'sending', 'uncertain'}) or (current and current[0] in {'sent', 'sending', 'uncertain'})
        if blocked:
            state = (current or previous)[0]
            skipped.append(f"{contact['email']}: {state} in send journal; excluded to prevent duplicates")
        else:
            eligible.append(contact)
    return eligible, skipped


def approve(task_id, accepted):
    future = pending.get(task_id)
    if future and not future.done():
        future.set_result(accepted is True)


def request_resend_preview(task_id):
    future = pending.get(task_id)
    if future and not future.done():
        future.set_result('resend_preview')


def read_contacts(path, subject, body, resend_as_new_campaign=False):
    if not path.strip():
        raise ValueError("Provide the Excel workbook path.")
    path = resolve_workbook_path(path)
    with path.open('rb') as source:
        book = load_workbook(source, read_only=True, data_only=True)
        try:
            rows = list(book.active.iter_rows(values_only=True))
        finally:
            book.close()
    if not rows:
        raise ValueError('Workbook is empty.')
    aliases = {'full name': 'name', 'email address': 'email', 'e-mail': 'email', 'email id': 'email', 'dept': 'department'}
    headers = [aliases.get(str(h or '').strip().lower(), str(h or '').strip().lower()) for h in rows[0]]
    if 'email' not in headers or 'name' not in headers:
        raise ValueError('Workbook needs Name and Email columns.')
    if len(headers) != len(set(headers)):
        raise ValueError('Workbook has duplicate column headings.')
    contacts, skipped, seen = [], [], set()
    for number, row in enumerate(rows[1:], 2):
        data = dict(zip(headers, [str(value or '').strip() for value in row]))
        email = data.get('email', '')
        reason = ''
        status = data.get('status', '').lower()
        if status == 'skip' or (status in {'sent', 'already sent'} and not resend_as_new_campaign):
            reason = 'already sent / excluded'
        elif not re.fullmatch(r'[^\s@,;<>]+@[^\s@,;<>]+\.[A-Za-z]{2,}', email):
            reason = 'invalid or missing email'
        elif email.casefold() in seen:
            reason = 'duplicate email'
        elif not data.get('name'):
            reason = 'missing name'
        if reason:
            skipped.append(f'Row {number}: {reason}')
            continue
        seen.add(email.casefold())
        def render(template):
            def replace(match):
                field = (match.group(1) or match.group(2)).strip().lower()
                if field not in data:
                    raise ValueError(f'Unknown template field: {field}')
                return data[field]
            return re.sub(r'\{\{([^{}]+)\}\}|\[([^\[\]]+)\]', replace, template)
        contact = dict(row=number, name=data['name'], email=email, subject=render(subject), body=render(body))
        if data.get('attachment'):
            attachment = Path(data['attachment']).expanduser()
            if not attachment.is_absolute(): attachment = path.parent / attachment
            attachment = attachment.resolve()
            if not attachment.is_file() or attachment.suffix.lower() != '.pdf':
                raise ValueError(f'Row {number}: attachment must be an existing PDF.')
            if attachment.stat().st_size > 18 * 1024 * 1024:
                raise ValueError(f'Row {number}: PDF exceeds the 18 MB attachment limit.')
            contact['attachment'] = str(attachment)
            contact['attachment_hash'] = hashlib.sha256(attachment.read_bytes()).hexdigest()
        contacts.append(contact)
    if not contacts:
        raise ValueError('No eligible recipients remain. ' + '; '.join(skipped))
    if len(contacts) > 100:
        raise ValueError('This workflow supports up to 100 recipients per campaign.')
    return contacts, skipped


async def run_campaign(browser, send, task_id, args):
    subject = str(args.get('subject', '')).strip()
    body = str(args.get('body', args.get('body_template', ''))).strip()
    if not subject or not body:
        return 'Failed: Provide the exact subject and body; previous email content is not inferred.'
    excel_path = resolve_workbook_path(str(args.get('excel_path', '')))
    args = {**args, 'excel_path': str(excel_path)}
    new_campaign = args.get('resend_as_new_campaign') is True
    contacts, skipped = read_contacts(str(excel_path), subject, body, new_campaign)
    await browser.launch(target_url='https://mail.google.com/mail/u/0/#inbox')
    if urlparse(await browser.get_current_url()).hostname != 'mail.google.com':
        await browser.navigate('https://mail.google.com/mail/u/0/#inbox')
    page = browser.page
    await page.get_by_text('Compose', exact=True).first.wait_for(state='visible', timeout=30000)
    account = page.locator('a[aria-label*="Google Account"]')
    label = await account.first.get_attribute('aria-label') if await account.count() else ''
    match = re.search(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', label or '')
    if not match:
        return 'Failed: Could not identify the Gmail sender. Open Gmail in English and sign in.'
    sender = match.group().lower()
    journal = sqlite3.connect(APP_DATA_DIR / 'mail_merge.db')
    journal.execute('CREATE TABLE IF NOT EXISTS deliveries (id TEXT PRIMARY KEY, email TEXT, status TEXT, detail TEXT)')
    journal.commit()
    tracking_warnings = []
    def record(contact, status, detail=''):
        journal.execute('INSERT OR REPLACE INTO deliveries VALUES (?,?,?,?)', (contact['id'], contact['email'], status, detail))
        # Preserve each campaign receipt and the default duplicate-prevention lookup.
        if contact['id'] != contact['base_id']:
            journal.execute('INSERT OR REPLACE INTO deliveries VALUES (?,?,?,?)', (contact['base_id'], contact['email'], status, detail))
        journal.commit()
        if args.get('update_tracking') is True:
            try:
                book = load_workbook(args['excel_path'])
                sheet = book.active
                columns = {str(c.value).lower(): c.column for c in sheet[1]}
                sheet.cell(contact['row'], columns['status'], status.title())
                if 'detail' in columns: sheet.cell(contact['row'], columns['detail'], detail)
                temp = Path(args['excel_path']).with_suffix('.pending.xlsx')
                book.save(temp)
                book.close()
                temp.replace(args['excel_path'])
            except Exception as exc:
                tracking_warnings.append(f"Tracking row {contact['row']} could not be updated: {exc}. Send journal remains authoritative.")
    source_contacts = contacts
    source_skipped = list(skipped)
    contacts, journal_skipped = filter_journal(journal, contacts, sender, task_id if new_campaign else None)
    skipped.extend(journal_skipped)
    dummy = any(c['email'].rsplit('@', 1)[1].lower() in {'example.com', 'example.org', 'example.net'} or c['email'].lower().endswith(('.test', '.invalid')) for c in contacts)
    future = asyncio.get_running_loop().create_future()
    pending[task_id] = future
    try:
        while True:
            blocked_reason = ('No eligible recipients remain. See excluded rows above.' if not contacts else
                              'Replace demo addresses with intended recipients in Excel before sending.' if dummy else '')
            await send(create_envelope('mail:preview', dict(taskId=task_id, sender=sender, contacts=contacts, skipped=skipped, canSend=bool(contacts) and not dummy, newCampaign=new_campaign, canResend=bool(journal_skipped) and not new_campaign, blockedReason=blocked_reason)))
            try:
                accepted = await asyncio.wait_for(future, timeout=600)
            except asyncio.TimeoutError:
                return 'Failed: Campaign review expired after ten minutes; no emails were sent.'
            if accepted == 'resend_preview' and not new_campaign:
                new_campaign = True
                contacts, journal_skipped = filter_journal(journal, source_contacts, sender, task_id)
                skipped = source_skipped + journal_skipped
                dummy = any(c['email'].rsplit('@', 1)[1].lower() in {'example.com', 'example.org', 'example.net'} or c['email'].lower().endswith(('.test', '.invalid')) for c in contacts)
                future = asyncio.get_running_loop().create_future()
                pending[task_id] = future
                continue  # A rebuilt preview always requires a separate approval.
            break
        if accepted is not True or dummy or not contacts:
            return 'Failed: Campaign was not sent. Review cancelled, or the list contains demo addresses/no eligible recipients.'
        if await page.locator('[role="dialog"]:visible').count():
            return 'Failed: Close existing Gmail compose dialogs before starting the campaign.'
        sent = 0
        for index, contact in enumerate(contacts, 1):
            send_started = False
            try:
                # Abort if the user switches accounts after approving the preview.
                if await account.first.get_attribute('aria-label') != label:
                    raise RuntimeError('Gmail account changed; approval no longer applies.')
                await send(create_envelope('mail:progress', dict(taskId=task_id, index=index, total=len(contacts), description=f"Composing {index}/{len(contacts)}: {contact['name']}")))
                await page.get_by_text('Compose', exact=True).first.click()
                dialog = page.locator('[role="dialog"]:visible').filter(has=page.locator('input[name="subjectbox"]'))
                await dialog.wait_for(state='visible')
                recipient = dialog.locator('input[name="to"], input[aria-label="To recipients"], textarea[name="to"]')
                await recipient.fill(contact['email'])
                await recipient.press('Tab')
                await asyncio.sleep(1)
                await dialog.locator('input[name="subjectbox"]').fill(contact['subject'])
                await asyncio.sleep(1)
                editor = dialog.locator('[contenteditable="true"][role="textbox"]')
                await editor.fill(contact['body'])
                if await editor.inner_text() != contact['body']:
                    raise RuntimeError('Gmail body verification failed.')
                if await dialog.locator('input[name="subjectbox"]').input_value() != contact['subject']:
                    raise RuntimeError('Gmail subject verification failed.')
                chips = await dialog.locator('[email]').evaluate_all('(els) => els.map(e => e.getAttribute("email"))')
                if set(e.lower() for e in chips) != {contact['email'].lower()}:
                    raise RuntimeError('Gmail recipient verification failed.')
                if contact.get('attachment'):
                    pdf_path = Path(contact['attachment'])
                    content = pdf_path.read_bytes()
                    if hashlib.sha256(content).hexdigest() != contact['attachment_hash']:
                        raise RuntimeError('Attachment changed after campaign approval.')
                    await dialog.locator('input[type="file"]').first.set_input_files(dict(name=pdf_path.name, mimeType='application/pdf', buffer=content))
                    await dialog.get_by_text(pdf_path.name, exact=True).first.wait_for(state='visible', timeout=30000)
                    # Gmail renders an upload progressbar while attachment bytes transfer.
                    await dialog.locator('[role="progressbar"]').wait_for(state='hidden', timeout=60000)
                await send(create_envelope('mail:progress', dict(taskId=task_id, index=index, total=len(contacts), description=f"Ready to send {index}/{len(contacts)}: {contact['name']}", screenshot=await browser.screenshot())))
                await asyncio.sleep(3)
                notice = page.get_by_text('Message sent', exact=True)
                if await notice.count() and await notice.first.is_visible():
                    await notice.first.wait_for(state='hidden', timeout=15000)
                if await account.first.get_attribute('aria-label') != label:
                    raise RuntimeError('Gmail sender changed during composition.')
                record(contact, 'sending')
                send_started = True
                await dialog.get_by_role('button', name=re.compile(r'^Send(?:\s|$)')).filter(has_not=page.locator('[aria-label="More send options"]')).first.click()
                await notice.first.wait_for(state='visible', timeout=15000)
                record(contact, 'sent')
                sent += 1
                await send(create_envelope('mail:progress', dict(taskId=task_id, index=index, total=len(contacts), description=f"Sent {sent}/{len(contacts)}: {contact['name']}", email=contact['email'], status='sent', screenshot=await browser.screenshot())))
                await asyncio.sleep(2)
            except BaseException as exc:
                record(contact, 'uncertain' if send_started else 'failed', str(exc)[:500])
                if isinstance(exc, asyncio.CancelledError):
                    raise
                await send(create_envelope('mail:progress', dict(taskId=task_id, index=index, total=len(contacts), description=f"Stopped at {contact['name']}: {exc}", email=contact['email'], status='uncertain' if send_started else 'failed')))
                return f"Failed: {sent}/{len(contacts)} sent; stopped at {contact['email']}. {'Send outcome uncertain; check Sent before retrying.' if send_started else str(exc)} Remaining recipients were not attempted."
        return f"Mail merge verified: {sent}/{len(contacts)} messages accepted by Gmail. Delivery to inboxes is not verified.\n\n" + '\n'.join(f"- {c['name']} ({c['email']}): sent" for c in contacts) + ('\n\nExcluded:\n' + '\n'.join(skipped) if skipped else '') + ('\n\nTracking warnings:\n' + '\n'.join(tracking_warnings) if tracking_warnings else '')
    finally:
        pending.pop(task_id, None)
        journal.close()
