"""Record one browser form's controls, map spreadsheet columns, replay sequentially."""
import asyncio
import hashlib
import json
import re
import sqlite3
from urllib.parse import urlparse
from backend.config import APP_DATA_DIR
from .workflow_support import resolve_path, output_directory, workbook_rows, review, progress, save_json

RECORDER = r'''() => {
  if (window.__ghostRecorder) return;
  const fields = new Map();
  const selector = el => {
    if (el.id) return '#' + CSS.escape(el.id);
    if (el.name) return el.tagName.toLowerCase() + '[name=' + JSON.stringify(el.name) + ']';
    const aria = el.getAttribute('aria-label');
    if (aria) return el.tagName.toLowerCase() + '[aria-label=' + JSON.stringify(aria) + ']';
    return null;
  };
  const track = event => {
    const el = event.target;
    if (!el.matches('input,textarea,select')) return;
    const type = el.type || el.tagName.toLowerCase();
    if (['password','file','hidden','submit','button','radio'].includes(type)) return;
    if (/password|otp|card.?number|cvv|pin/i.test([el.name, el.id, el.autocomplete].join(' '))) return;
    const sel = selector(el);
    if (!sel || document.querySelectorAll(sel).length !== 1) return;
    fields.set(sel, {selector:sel, label:el.labels?.[0]?.innerText || el.getAttribute('aria-label') || el.name || el.id, type, options:el.tagName === 'SELECT' ? [...el.options].map(o=>({value:o.value,label:o.text})) : []});
  };
  const state = {fields, submitSelector:null};
  const blockSubmit = event => {
    const button = event.submitter;
    if(button) state.submitSelector = selector(button);
    event.preventDefault(); event.stopImmediatePropagation();
  };
  const blockClick = event => {
    const button = event.target.closest('button,input[type=submit]');
    if (button && button.form && (button.type === 'submit' || !button.type)) {
      state.submitSelector = selector(button);
      event.preventDefault(); event.stopImmediatePropagation();
    }
  };
  document.addEventListener('input', track, true);
  document.addEventListener('change', track, true);
  document.addEventListener('submit', blockSubmit, true);
  document.addEventListener('click', blockClick, true);
  state.cleanup = () => {
    document.removeEventListener('input',track,true); document.removeEventListener('change',track,true);
    document.removeEventListener('submit',blockSubmit,true); document.removeEventListener('click',blockClick,true);
    delete window.__ghostRecorder;
  };
  window.__ghostRecorder = state;
}'''


def validate_recipe(recipe):
    parsed = urlparse(recipe.get('url', ''))
    if parsed.scheme not in {'https', 'http', 'file'} or parsed.username or parsed.password:
        raise ValueError('Recipe requires a browser URL without embedded credentials.')
    if any(part in {'pay', 'payment', 'payments', 'checkout'} for part in parsed.path.lower().split('/')):
        raise ValueError('Payment and checkout forms cannot be recorded or replayed.')
    fields = recipe.get('fields', [])
    if not fields or len(fields) > 50: raise ValueError('Record between 1 and 50 form fields.')
    seen = set()
    for field in fields:
        selector = field.get('selector', '')
        if not selector or selector in seen: raise ValueError('Every field must have a unique selector.')
        if field.get('type') not in {'text', 'email', 'tel', 'url', 'number', 'date', 'datetime-local', 'month', 'week', 'time', 'search', 'textarea', 'select-one', 'checkbox'}:
            raise ValueError('Unsupported or sensitive field type in recording.')
        seen.add(selector)


def map_rows(fields, mapping, rows):
    prepared = []
    for number, data in rows:
        values = []
        for field in fields:
            column = mapping.get(field['selector'])
            if column not in data: raise ValueError(f"Choose a spreadsheet column for {field['label']}")
            value = data[column]
            if field['type'] == 'checkbox':
                if value.lower() not in {'true','false','yes','no','1','0'}: raise ValueError(f'Row {number}: checkbox requires yes/no or true/false')
                value = value.lower() in {'true','yes','1'}
            if field['type'] == 'select-one':
                options = field.get('options', [])
                matches = [o for o in options if o['value'] == value or o['label'] == value]
                if len(matches) != 1: raise ValueError(f'Row {number}: select option is missing or ambiguous: {value}')
                value = matches[0]['value']
            values.append(dict(selector=field['selector'], type=field['type'], value=value))
        prepared.append(dict(row=number, values=values))
    # Exact duplicate rows should never be submitted twice in a single batch.
    fingerprints = [json.dumps(r['values'], sort_keys=True) for r in prepared]
    if len(fingerprints) != len(set(fingerprints)):
        raise ValueError('Spreadsheet contains duplicate mapped rows. Remove duplicates before replay.')
    return prepared


async def run_form(executor, args):
    headers, rows = workbook_rows(resolve_path(args.get('excel_path')))
    out = output_directory(args.get('output_dir'), 'form-replay')
    recipe = None
    if args.get('recipe_path'):
        recipe = json.loads(resolve_path(args['recipe_path']).read_text(encoding='utf-8'))
    target_url = args.get('url') or (recipe.get('url') if recipe else None)
    await executor.browser.launch(target_url=target_url)
    page = executor.browser.page
    if not recipe:
        url = args.get('url') or await executor.browser.get_current_url()
        if urlparse(url).scheme not in {'https', 'http', 'file'}: raise ValueError('Open the browser form or provide its URL.')
        if page.url != url: await page.goto(url, wait_until='domcontentloaded')
        await page.evaluate(RECORDER)
        try:
            response = await review(executor.send, executor.task_id, 'record', title='Demonstrate one browser form', description='Fill the fields once in the browser and click its normal Submit button to capture it. Standard form submission is blocked while recording. Then click Finish recording here. Use only a form you are authorized to automate; custom JavaScript actions may not be intercepted.', url=page.url)
            if response.get('accepted') is not True: return 'Failed: Form recording cancelled.'
            snapshot = await page.evaluate('() => window.__ghostRecorder ? {fields:[...window.__ghostRecorder.fields.values()], submitSelector:window.__ghostRecorder.submitSelector} : null')
            if not snapshot: raise ValueError('Recording was lost after navigation. Record a single-page form without navigating away.')
            recipe = dict(url=page.url, **snapshot)
        finally:
            await page.evaluate('() => window.__ghostRecorder?.cleanup()')
    validate_recipe(recipe)
    response = await review(executor.send, executor.task_id, 'mapping', title='Map fields and review replay', fields=recipe['fields'], headers=headers, rows=[dict(row=n, data=d) for n,d in rows], url=recipe['url'], submitSelector=recipe.get('submitSelector'), mapping=recipe.get('mapping', {}), successSelector=recipe.get('successSelector', ''))
    if response.get('accepted') is not True: return 'Failed: Form replay cancelled.'
    prepared = map_rows(recipe['fields'], response.get('mapping', {}), rows)
    submit = response.get('submit') is True
    success = str(response.get('successSelector', '')).strip()
    if submit and (not recipe.get('submitSelector') or not success):
        raise ValueError('Submitting requires a captured Submit control and a success-message CSS selector.')
    recipe.update(mapping=response['mapping'], successSelector=success)
    save_json(out / 'recipe.json', recipe)
    results = []
    journal = sqlite3.connect(APP_DATA_DIR / 'form_replay.db')
    journal.execute('CREATE TABLE IF NOT EXISTS submissions (id TEXT PRIMARY KEY, status TEXT)')
    journal.commit()
    try:
        for index, item in enumerate(prepared, 1):
            fingerprint = hashlib.sha256(json.dumps([recipe['url'], recipe.get('submitSelector'), item['values']], sort_keys=True).encode()).hexdigest()
            previous = journal.execute('SELECT status FROM submissions WHERE id=?', (fingerprint,)).fetchone()
            if submit and previous:
                results.append(dict(row=item['row'], status='skipped', detail=f'Journal: {previous[0]}; reconcile before resubmitting'))
                save_json(out / 'results.json', results)
                continue
            started = False
            try:
                await page.goto(recipe['url'], wait_until='domcontentloaded')
                if page.url != recipe['url']: raise ValueError('Form redirected; record its current URL before replaying.')
                for value in item['values']:
                    locator = page.locator(value['selector'])
                    if await locator.count() != 1: raise ValueError('Recorded field is no longer unique')
                    actual = await locator.evaluate('(el) => ({type:el.type || el.tagName.toLowerCase(), sensitive:/password|otp|card.?number|cvv|pin/i.test([el.name,el.id,el.autocomplete].join(" "))})')
                    if actual['type'] != value['type'] or actual['sensitive']: raise ValueError('Recorded field changed or is sensitive')
                    if value['type'] == 'checkbox':
                        await locator.set_checked(value['value'])
                        verified = await locator.is_checked() == value['value']
                    elif value['type'] == 'select-one':
                        await locator.select_option(value['value'])
                        verified = await locator.input_value() == value['value']
                    else:
                        await locator.fill(value['value'])
                        verified = await locator.input_value() == value['value']
                    if not verified: raise ValueError('Browser did not retain the requested field value')
                    await asyncio.sleep(0.4)
                await progress(executor.send, executor.task_id, index, len(prepared), f"Row {item['row']} filled and checked", await executor.browser.screenshot())
                await asyncio.sleep(2)
                if submit:
                    signal = page.locator(success)
                    if await signal.count() and await signal.first.is_visible(): raise ValueError('Success indicator was visible before submission; use a more specific selector')
                    button = page.locator(recipe['submitSelector'])
                    if await button.count() != 1: raise ValueError('Submit control is no longer unique')
                    label = await button.evaluate('(el) => [el.textContent,el.value,el.getAttribute("aria-label")].join(" ")')
                    if re.search(r'\b(pay|purchase|place order|confirm payment)\b', label, re.I):
                        raise ValueError('Payment submission is not supported by form replay.')
                    journal.execute('INSERT INTO submissions VALUES (?,?)', (fingerprint, 'uncertain'))
                    journal.commit()
                    started = True
                    await button.click()
                    await signal.wait_for(state='visible', timeout=15000)
                    journal.execute('UPDATE submissions SET status=? WHERE id=?', ('submitted', fingerprint))
                    journal.commit()
                results.append(dict(row=item['row'], status='submitted' if submit else 'filled only'))
                save_json(out / 'results.json', results)
                await progress(executor.send, executor.task_id, index, len(prepared), f"Row {item['row']}: {results[-1]['status']}", await executor.browser.screenshot())
                await asyncio.sleep(1)
            except BaseException as exc:
                results.append(dict(row=item['row'], status='uncertain' if started else 'failed', detail=str(exc)))
                save_json(out / 'results.json', results)
                if isinstance(exc, asyncio.CancelledError): raise
                return f'Failed: Stopped at row {item["row"]}: {exc}. Remaining rows not attempted.\nResults: {out / "results.json"}'
    finally:
        journal.close()
    uncertain_skips = any('uncertain' in r.get('detail', '') for r in results)
    return f'{"Failed:" if uncertain_skips else "WORKFLOW_VERIFIED:"} Form replay finished. ' + ', '.join(f"row {r['row']}: {r['status']}" for r in results) + f'\nRecipe: {out / "recipe.json"}\nResults: {out / "results.json"}'
