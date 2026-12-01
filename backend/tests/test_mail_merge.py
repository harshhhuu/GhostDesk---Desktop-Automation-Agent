import tempfile
import unittest
from pathlib import Path
from openpyxl import Workbook
from backend.automation.mail_merge import read_contacts, approve, pending
import asyncio
import sqlite3
from unittest.mock import AsyncMock, MagicMock, patch
from backend.automation.mail_merge import filter_journal, requests_new_campaign, run_campaign, request_resend_preview


class ResendTests(unittest.TestCase):
    def test_explicit_current_command(self):
        self.assertTrue(requests_new_campaign('Preview first. Resend as new Campaign'))
        self.assertTrue(requests_new_campaign('Resend as a new campaign.'))
        for text in ['send emails', 'do not resend as a new campaign', "don't resend as new campaign"]:
            self.assertFalse(requests_new_campaign(text))

    def test_journal_resend_scoping_and_uncertain_protection(self):
        journal = sqlite3.connect(':memory:')
        self.addCleanup(journal.close)
        journal.execute('CREATE TABLE deliveries (id TEXT PRIMARY KEY, email TEXT, status TEXT, detail TEXT)')
        contacts = [dict(email='demo@recipient.com', subject='Meeting', body='Hello')]
        original, _ = filter_journal(journal, contacts, 'sender@sender.com')
        base_id = original[0]['id']
        journal.execute('INSERT INTO deliveries VALUES (?,?,?,?)', (base_id, contacts[0]['email'], 'sent', ''))
        self.assertEqual(filter_journal(journal, contacts, 'sender@sender.com')[0], [])
        resend, _ = filter_journal(journal, contacts, 'sender@sender.com', 'new-task')
        self.assertEqual(len(resend), 1)
        resend_id = resend[0]['id']
        self.assertNotEqual(resend_id, base_id)
        journal.execute('INSERT INTO deliveries VALUES (?,?,?,?)', (resend_id, contacts[0]['email'], 'sent', ''))
        self.assertEqual(filter_journal(journal, contacts, 'sender@sender.com', 'new-task')[0], [])
        journal.execute("UPDATE deliveries SET status='uncertain' WHERE id=?", (base_id,))
        self.assertEqual(filter_journal(journal, contacts, 'sender@sender.com', 'another-task')[0], [])

    def test_resend_includes_sent_but_preserves_skip_and_duplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'contacts.xlsx'
            book = Workbook()
            for row in [['Name', 'Email', 'Status'], ['A', 'a@recipient.com', 'Sent'], ['B', 'b@recipient.com', 'Skip'], ['A again', 'A@recipient.com', '']]:
                book.active.append(row)
            book.save(path)
            contacts, skipped = read_contacts(str(path), 'Meeting', 'Dear {{Name}}', True)
            self.assertEqual([c['name'] for c in contacts], ['A'])
            self.assertEqual(len(skipped), 2)


class ResendPreviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_new_campaign_requires_approval_and_cancel_sends_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'contacts.xlsx'
            book = Workbook()
            book.active.append(['Name', 'Email'])
            book.active.append(['Demo', 'demo@recipient.com'])
            book.save(path)
            browser = MagicMock()
            browser.launch = AsyncMock()
            browser.get_current_url = AsyncMock(return_value='https://mail.google.com/mail/u/0/#inbox')
            browser.page.get_by_text.return_value.first.wait_for = AsyncMock()
            account = browser.page.locator.return_value
            account.count = AsyncMock(return_value=1)
            account.first.get_attribute = AsyncMock(return_value='Google Account: sender@sender.com')
            with sqlite3.connect(root / 'mail_merge.db') as journal:
                journal.execute('CREATE TABLE deliveries (id TEXT PRIMARY KEY, email TEXT, status TEXT, detail TEXT)')
                contacts, _ = read_contacts(str(path), 'Meeting', 'Hello')
                contacts, _ = filter_journal(journal, contacts, 'sender@sender.com')
                journal.execute('INSERT INTO deliveries VALUES (?,?,?,?)', (contacts[0]['id'], contacts[0]['email'], 'sent', ''))
            journal.close()
            previews = []
            async def send(event):
                previews.append(event)
                if len(previews) == 1:
                    self.assertEqual(event['payload']['contacts'], [])
                    self.assertTrue(event['payload']['canResend'])
                    request_resend_preview('resend-test')
                else:
                    self.assertEqual(len(event['payload']['contacts']), 1)
                    self.assertTrue(event['payload']['newCampaign'])
                    self.assertTrue(event['payload']['canSend'])
                    approve('resend-test', False)
            with patch('backend.automation.mail_merge.APP_DATA_DIR', root):
                result = await run_campaign(browser, send, 'resend-test', dict(excel_path=str(path), subject='Meeting', body='Hello'))
            self.assertIn('not sent', result)
            self.assertEqual(len(previews), 2)
            self.assertNotIn('resend-test', pending)
            browser.page.get_by_text.return_value.first.click.assert_not_called()


class ContactsTests(unittest.TestCase):
    def read(self, rows, body='Dear {{Name}} from {{Department}}'):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'contacts.xlsx'
            book = Workbook()
            for row in rows:
                book.active.append(row)
            book.save(path)
            return read_contacts(str(path), 'Meeting for [Name]', body)

    def test_exclusions_and_personalization(self):
        contacts, skipped = self.read([
            ['Name', 'Email', 'Department', 'Status'],
            ['One', 'one@example.com', 'MCA', 'Sent'],
            ['Two', 'two@example.com', 'MCA', 'Pending'],
            ['Duplicate', 'TWO@example.com', 'MCA', ''],
            ['Bad', 'not-an-email', 'MCA', ''],
            ['Excluded', 'skip@example.com', 'MCA', 'Skip'],
        ])
        self.assertEqual(len(contacts), 1)
        self.assertEqual(len(skipped), 4)
        self.assertEqual(contacts[0]['body'], 'Dear Two from MCA')
        self.assertEqual(contacts[0]['subject'], 'Meeting for Two')

    def test_unknown_placeholder_stops(self):
        with self.assertRaisesRegex(ValueError, 'Unknown template field'):
            self.read([['Name', 'Email'], ['A', 'a@example.com']], '{{Unknown}}')

    def test_missing_headers(self):
        with self.assertRaisesRegex(ValueError, 'Name and Email'):
            self.read([['Address'], ['a@example.com']])

    def test_duplicate_headers(self):
        with self.assertRaisesRegex(ValueError, 'duplicate column'):
            self.read([['Name', 'Email', 'email address'], ['A', 'a@example.com', 'b@example.com']])

    def test_no_eligible_rows(self):
        with self.assertRaisesRegex(ValueError, 'No eligible'):
            self.read([['Name', 'Email'], ['A', '']])

class ApprovalTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_explicit_boolean_approves(self):
        for supplied in ('true', None, False, True):
            future = asyncio.get_running_loop().create_future()
            pending['test-task'] = future
            try:
                approve('unknown-task', True)
                self.assertFalse(future.done())
                approve('test-task', supplied)
                self.assertEqual(await future, supplied is True)
                approve('test-task', False)
                self.assertEqual(future.result(), supplied is True)
            finally:
                pending.pop('test-task', None)

if __name__ == '__main__':
    unittest.main()
