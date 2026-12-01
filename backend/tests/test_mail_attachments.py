"""Local DOM fixture only: no Gmail network connections or real email sends."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from openpyxl import Workbook, load_workbook
from playwright.async_api import async_playwright
from backend.automation.mail_merge import run_campaign, approve
from demo.create_workflow_samples import write_pdf

HTML = '''<a aria-label="Google Account: Demo (sender@unit.local)">Account</a>
<button id="compose" onclick="document.querySelector('#dialog').hidden=false">Compose</button>
<div id="dialog" role="dialog" hidden>
<input name="to" onblur="document.querySelector('#chip').setAttribute('email',this.value)"><span id="chip"></span>
<input name="subjectbox"><div contenteditable="true" role="textbox"></div>
<input type="file" onchange="document.querySelector('#filename').textContent=this.files[0].name"><span id="filename"></span>
<button aria-label="Send" onclick="window.sent=(window.sent||0)+1;document.querySelector('#dialog').hidden=true;document.querySelector('#notice').hidden=false">Send</button>
</div><div id="notice" hidden>Message sent</div>'''


class AttachmentTests(unittest.IsolatedAsyncioTestCase):
    async def test_attach_review_send_track_and_skip_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_pdf(root / 'certificate.pdf', ['DEMO CERTIFICATE', 'Test Recipient'])
            book = Workbook()
            book.active.append(['Name','Email','Attachment','Status','Detail'])
            book.active.append(['Test Recipient','recipient@unit.local',str(root/'certificate.pdf'),'Pending',''])
            path = root / 'contacts.xlsx'
            book.save(path)
            async with async_playwright() as playwright:
                chromium = await playwright.chromium.launch(headless=True)
                page = await chromium.new_page()
                await page.set_content(HTML)
                class Browser:
                    async def launch(self, target_url=None): pass
                    async def get_current_url(self): return 'https://mail.google.com/mail/u/0/#inbox'
                    async def screenshot(self): return ''
                browser = Browser()
                browser.page = page
                async def send(event):
                    if event['type'] == 'mail:preview':
                        self.assertEqual(event['payload']['contacts'][0]['attachment'], str(root/'certificate.pdf'))
                        approve(event['payload']['taskId'], True)
                with patch('backend.automation.mail_merge.APP_DATA_DIR', root):
                    result = await run_campaign(browser, send, 'attachment-test', dict(excel_path=str(path), subject='Demo', body='Dear {{Name}}', update_tracking=True))
                    self.assertTrue(result.startswith('Mail merge verified:'), result)
                    self.assertEqual(await page.evaluate('window.sent'), 1)
                    book = load_workbook(path)
                    self.assertEqual(book.active['D2'].value, 'Sent')
                    book.close()
                    # Explicit workbook status exclusion prevents a second attempt.
                    with self.assertRaisesRegex(ValueError, 'No eligible'):
                        await run_campaign(browser, send, 'attachment-test', dict(excel_path=str(path), subject='Demo', body='Dear {{Name}}'))
                    # Explicit resend includes the Sent row but still uses a fresh approval.
                    await page.evaluate("document.querySelector('#notice').hidden=true")
                    result = await run_campaign(browser, send, 'resend-test', dict(excel_path=str(path), subject='Demo', body='Dear {{Name}}', resend_as_new_campaign=True))
                    self.assertTrue(result.startswith('Mail merge verified:'), result)
                    self.assertEqual(await page.evaluate('window.sent'), 2)
                await chromium.close()

if __name__ == '__main__': unittest.main()
