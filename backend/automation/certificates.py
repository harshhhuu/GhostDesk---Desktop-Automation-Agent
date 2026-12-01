"""Generate personalized Word/PDF certificates and a distribution workbook."""
import asyncio
import json
import re
from pathlib import Path
from docx import Document
from openpyxl import Workbook
from .workflow_support import resolve_path, output_directory, workbook_rows, save_json, progress


def paragraphs(container):
    yield from container.paragraphs
    for table in container.tables:
        for row in table.rows:
            for cell in row.cells:
                yield from paragraphs(cell)


def fill_template(template, destination, values):
    """Replace tokens even across runs while retaining surrounding run formatting."""
    doc = Document(template)
    groups = [doc]
    for section in doc.sections:
        groups.extend([section.header, section.footer, section.first_page_header, section.first_page_footer])
    replaced = set()
    for group in groups:
        for paragraph in paragraphs(group):
            for match in reversed(list(re.finditer(r'\{\{\s*([^{}]+?)\s*\}\}', paragraph.text))):
                field = match.group(1).casefold()
                if field not in values:
                    raise ValueError(f'Template placeholder needs a value: {match.group(1)}')
                start, end = match.span()
                offset = 0
                for run in paragraph.runs:
                    before, after = offset, offset + len(run.text)
                    offset = after
                    if after <= start or before >= end:
                        continue
                    left = run.text[:max(0, start-before)]
                    right = run.text[max(0, end-before):] if after > end else ''
                    run.text = left + (str(values[field]) if before <= start < after else '') + right
                replaced.add(field)
    if 'name' not in replaced:
        raise ValueError('Template must contain {{Name}} in a normal paragraph or table (not a text box).')
    if any('{{' in p.text for group in groups for p in paragraphs(group)):
        raise ValueError('An unresolved placeholder remains in the certificate.')
    doc.save(destination)


async def run_certificates(executor, args):
    template = resolve_path(args.get('template_path'))
    source = resolve_path(args.get('excel_path'))
    if template.suffix.lower() != '.docx':
        raise ValueError('Certificate template must be a .docx file.')
    headers, rows = workbook_rows(source)
    if not {'name', 'email', 'attendance'}.issubset({h.lower() for h in headers}):
        raise ValueError('Attendance workbook requires Name, Email and Attendance columns.')
    out = output_directory(args.get('output_dir'), 'certificates')
    manifest = []
    seen = set()
    tracking = Workbook()
    sheet = tracking.active
    sheet.title = 'Distribution'
    sheet.append(['Name', 'Email', 'Department', 'Attachment', 'Status', 'Source Row', 'Detail'])
    tracking_path = out / 'distribution.xlsx'
    def persist():
        for row in sheet:
            for cell in row:
                if isinstance(cell.value, str): cell.data_type = 's'
        tracking.save(tracking_path)
        save_json(out / 'manifest.json', manifest)
    for index, (number, raw) in enumerate(rows, 1):
        data = {k.casefold(): v.strip() for k, v in raw.items()}
        item = dict(row=number, name=data['name'], email=data['email'], status='pending')
        manifest.append(item)
        reason = ''
        if data['attendance'].casefold() != 'present': reason = 'Attendance is not Present'
        elif not data['name']: reason = 'Missing name'
        elif not re.fullmatch(r'[^\s@,;<>]+@[^\s@,;<>]+\.[A-Za-z]{2,}', data['email']): reason = 'Invalid email'
        elif data['email'].casefold() in seen: reason = 'Duplicate recipient'
        if reason:
            item.update(status='skipped', detail=reason)
            sheet.append([data['name'], data['email'], data.get('department', ''), '', 'Skip', number, reason])
            persist()
            continue
        seen.add(data['email'].casefold())
        await progress(executor.send, executor.task_id, index, len(rows), f"Generating certificate for {data['name']}")
        values = {**{str(k).casefold(): str(v) for k, v in args.get('fields', {}).items()}, **data}
        stem = f"{number:03d}-" + re.sub(r'[^\w-]+', '-', data['name'])[:60]
        docx, pdf = out / (stem + '.docx'), out / (stem + '.pdf')
        try:
            fill_template(template, docx, values)
            # Dedicated Word instance: never close or change an unrelated user's document.
            code = f'''import pythoncom, win32com.client
pythoncom.CoInitialize()
app = win32com.client.DispatchEx("Word.Application")
app.Visible = True
app.AutomationSecurity = 3
doc = None
try:
    doc = app.Documents.Open({str(docx)!r}, ReadOnly=True, AddToRecentFiles=False)
    doc.Repaginate()
    doc.ExportAsFixedFormat({str(pdf)!r}, 17)
    print("PDF_EXPORTED")
finally:
    if doc is not None: doc.Close(False)
    app.Quit()
'''
            result = await executor._get_desktop().run_python(code)
            if 'PDF_EXPORTED' not in result or result.lower().startswith(('error', 'python script timed out')):
                raise RuntimeError(result)
            from pypdf import PdfReader
            pdf_text = ' '.join(page.extract_text() or '' for page in PdfReader(pdf).pages)
            if data['name'].casefold() not in ' '.join(pdf_text.split()).casefold():
                raise ValueError('Exported PDF did not contain the participant name.')
            item.update(status='generated', pdf=str(pdf))
            status = 'Sent' if data.get('status', '').casefold() == 'sent' else 'Pending'
            sheet.append([data['name'], data['email'], data.get('department', ''), str(pdf), status, number, 'PDF name verified'])
            persist()
            await executor._get_desktop().open_application(str(pdf))
            await asyncio.sleep(1)
            try: screenshot = await executor._get_desktop().take_screenshot()
            except Exception: screenshot = None
            await progress(executor.send, executor.task_id, index, len(rows), f"PDF verified for {data['name']}", screenshot)
        except Exception as exc:
            item.update(status='failed', detail=str(exc))
            sheet.append([data['name'], data['email'], data.get('department', ''), '', 'Skip', number, str(exc)[:1000]])
            persist()
    generated = sum(x['status'] == 'generated' for x in manifest)
    failures = sum(x['status'] == 'failed' for x in manifest)
    if args.get('send_emails') is True and generated:
        from .mail_merge import run_campaign
        result = await run_campaign(executor.browser, executor.send, executor.task_id, dict(excel_path=str(tracking_path), subject=args.get('subject', ''), body=args.get('body', ''), update_tracking=True))
        if result.startswith('Failed:'):
            return f'Failed: Certificates generated: {generated}. Distribution incomplete. {result}\nTracking: {tracking_path}'
    else:
        result = 'No eligible certificates available to email.' if args.get('send_emails') is True else 'Emails not requested. Use distribution.xlsx for a reviewed mail campaign.'
    await executor._get_desktop().open_application(str(tracking_path))
    prefix = 'Failed:' if failures or not generated else 'WORKFLOW_VERIFIED:'
    return f'{prefix} {generated} PDFs generated; {failures} generation failures.\nTracking: {tracking_path}\nManifest: {out / "manifest.json"}\n{result}'
