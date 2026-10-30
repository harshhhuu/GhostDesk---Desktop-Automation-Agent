import tempfile
import unittest
from pathlib import Path
from openpyxl import Workbook
from backend.automation.mail_merge import read_contacts, approve, pending
import asyncio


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
