import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from decimal import Decimal
from docx import Document
from openpyxl import load_workbook
from backend.automation.certificates import fill_template
from backend.automation.invoice_workflow import validate_extraction, labeled_fields, write_dashboard, run_invoices
from backend.automation.form_workflow import validate_recipe, map_rows, run_form
from backend.automation.workflow_support import review, respond
from demo.create_workflow_samples import create_samples


class ArtifactTests(unittest.TestCase):
    def test_template_replaces_split_runs_and_preserves_bold(self):
        with tempfile.TemporaryDirectory() as directory:
            root = create_samples(directory)
            target = root / 'result.docx'
            fill_template(root / 'certificate_template.docx', target, dict(name='Demo Person', workshop='Local Workshop', date='2026-10-30', department='MCA'))
            doc = Document(target)
            self.assertNotIn('{{', '\n'.join(p.text for p in doc.paragraphs))
            name = next(p for p in doc.paragraphs if p.text == 'Demo Person')
            self.assertTrue(name.runs[0].bold)

    def test_mismatched_total_is_excluded_from_dashboard(self):
        text = 'Vendor: Demo\nInvoice Number: ONE\nDate: 2026-10-30\nCurrency: INR\nSubtotal: 100.00\nTax: 18.00\nTotal: 999.00'
        values, issues = validate_extraction(text, labeled_fields(text))
        self.assertIn('Subtotal + tax does not match total', issues)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'dashboard.xlsx'
            write_dashboard([dict(source='test.pdf', text=text, values=values, issues=issues)], path)
            book = load_workbook(path)
            self.assertEqual(book['Invoices']['I2'].value, 'Review')
            self.assertEqual(book['Dashboard']['A2'].value, 'No validated invoices')
            book.close()

    def test_invented_model_evidence_is_rejected(self):
        values, issues = validate_extraction('Vendor: Actual', {'vendor': {'value': 'Invented', 'evidence': 'Vendor: Invented'}})
        self.assertEqual(values['vendor'], '')
        self.assertTrue(issues)

    def test_sensitive_recording_and_duplicate_rows_rejected(self):
        with self.assertRaises(ValueError):
            validate_recipe({'url':'https://example.com', 'fields':[dict(selector='#secret', label='Password', type='password')]})
        fields = [dict(selector='#name', label='Name', type='text')]
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            map_rows(fields, {'#name':'Name'}, [(2, {'Name':'Same'}), (3, {'Name':'Same'})])


class WorkflowTests(unittest.IsolatedAsyncioTestCase):
    async def test_review_token_cannot_approve_another_preview(self):
        async def send(event):
            if event['type'] == 'workflow:review':
                payload = event['payload']
                respond('test', 'wrong-token', {'accepted': True})
                respond('test', payload['token'], {'accepted': False})
        self.assertEqual(await review(send, 'test', 'record'), {'accepted': False})

    async def test_invoice_pipeline_with_real_local_pdfs(self):
        class Desktop:
            async def open_application(self, path): return 'Opened'
        class NoModel:
            async def generate(self, **kwargs): raise AssertionError('Fixtures should parse without model')
        async def send(event): pass
        with tempfile.TemporaryDirectory() as directory:
            root = create_samples(directory)
            executor = SimpleNamespace(send=send, task_id='invoice-local', provider=NoModel(), _get_desktop=lambda: Desktop())
            result = await run_invoices(executor, dict(folder_path=str(root / 'invoices'), output_dir=str(root / 'output')))
            self.assertTrue(result.startswith('WORKFLOW_VERIFIED:'))
            report = next((root / 'output').glob('*/expenses.xlsx'))
            book = load_workbook(report)
            self.assertEqual(book['Invoices'].max_row, 4)
            self.assertEqual(book['Invoices']['I4'].value, 'Review')
            self.assertEqual(len(book['Dashboard']._charts), 1)
            self.assertEqual(sum(row[2].value for row in list(book['Dashboard'])[1:]), 1770)
            book.close()

    async def test_record_map_submit_and_resume_on_local_form(self):
        from playwright.async_api import async_playwright
        with tempfile.TemporaryDirectory() as directory:
            root = create_samples(directory)
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(headless=True)
                page = await browser.new_page()
                class Browser:
                    async def launch(self, target_url=None):
                        if target_url:
                            await page.goto(target_url)
                    async def get_current_url(self): return page.url
                    async def screenshot(self): return ''
                wrapper = Browser()
                wrapper.page = page
                submit_counts = []
                async def send(event):
                    if event['type'] != 'workflow:review': return
                    payload = event['payload']
                    if payload['kind'] == 'record':
                        await page.locator('#name').fill('Demonstration')
                        await page.locator('#email').fill('demo@example.com')
                        await page.locator('#department').select_option('MBA')
                        await page.locator('#confirmed').check()
                        await page.locator('#submit').click()
                        self.assertFalse(await page.locator('#success').is_visible(), 'Teaching must not submit')
                        response = dict(accepted=True)
                    else:
                        response = dict(accepted=True, mapping={'#name':'Name','#email':'Email','#department':'Department','#confirmed':'Confirmed'}, submit=True, successSelector='#success')
                    respond('form-local', payload['token'], response)
                executor = SimpleNamespace(browser=wrapper, send=send, task_id='form-local')
                with patch('backend.automation.form_workflow.APP_DATA_DIR', root):
                    result = await run_form(executor, dict(excel_path=str(root / 'form_rows.xlsx'), url=(root / 'registration.html').as_uri(), output_dir=str(root / 'output')))
                    self.assertTrue(result.startswith('WORKFLOW_VERIFIED:'), result)
                    stored = await page.evaluate("JSON.parse(localStorage.getItem('ghostdesk-demo-submissions'))")
                    self.assertEqual([r['name'] for r in stored], ['Demo One','Demo Two'])
                    recipe = next((root / 'output').glob('*/recipe.json'))
                    result = await run_form(executor, dict(excel_path=str(root / 'form_rows.xlsx'), recipe_path=str(recipe), output_dir=str(root / 'output')))
                    self.assertIn('skipped', result)
                    stored = await page.evaluate("JSON.parse(localStorage.getItem('ghostdesk-demo-submissions'))")
                    self.assertEqual(len(stored), 2)
                await browser.close()

if __name__ == '__main__': unittest.main()
