import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.attachment_content import conversation_files, document_to_word, read_document_text
from demo.create_workflow_samples import write_pdf


class AttachmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pdf = self.root / 'resume.pdf'
        write_pdf(self.pdf, ['Demo Candidate', 'Skills: Python and SQL', 'Education: MCA'])

    def test_pdf_is_extracted_not_binary(self):
        text = read_document_text(self.pdf)
        self.assertIn('Skills: Python and SQL', text)
        self.assertNotIn('%PDF', text)

    def test_followup_retains_source_and_isolates_conversations(self):
        metadata = [{'path': str(self.pdf), 'name': 'resume.pdf'}]
        conversation_files(self.root, 'first', metadata)
        self.assertEqual(conversation_files(self.root, 'first'), metadata)
        self.assertEqual(conversation_files(self.root, 'second'), [])
        self.assertTrue(self.pdf.exists())
        with patch('backend.attachment_content.time.time', return_value=10**12):
            self.assertEqual(conversation_files(self.root, 'first'), [])

    def test_followup_word_contains_actual_source(self):
        conversation_files(self.root, 'first', [{'path': str(self.pdf)}])
        source = conversation_files(self.root, 'first')[0]['path']
        output = document_to_word(source, self.root / 'details.docx')
        text = read_document_text(output)
        self.assertIn('Demo Candidate', text)
        self.assertIn('Education: MCA', text)
        self.assertNotIn('placeholder', text)

    def test_missing_source_does_not_create_placeholder(self):
        output = self.root / 'details.docx'
        with self.assertRaisesRegex(ValueError, 'missing'):
            document_to_word(self.root / 'gone.pdf', output)
        self.assertFalse(output.exists())

    def test_scanned_pdf_fails_without_creating_document(self):
        from pypdf import PdfWriter
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        writer.write(self.root / 'scan.pdf')
        with self.assertRaisesRegex(ValueError, 'No readable text'):
            document_to_word(self.root / 'scan.pdf', self.root / 'out.docx')
        self.assertFalse((self.root / 'out.docx').exists())

    def test_existing_document_preserved(self):
        output = self.root / 'details.docx'
        document_to_word(self.pdf, output)
        before = output.read_bytes()
        with self.assertRaisesRegex(ValueError, 'already exists'):
            document_to_word(self.pdf, output)
        self.assertEqual(output.read_bytes(), before)

    def test_word_table_content(self):
        from docx import Document
        doc = Document()
        doc.add_table(rows=1, cols=1).cell(0, 0).text = 'Table-only skills'
        path = self.root / 'table.docx'
        doc.save(path)
        self.assertIn('Table-only skills', read_document_text(path))

    def test_powerpoint_iteration(self):
        from pptx import Presentation
        deck = Presentation()
        deck.slides.add_slide(deck.slide_layouts[0]).shapes.title.text = 'Demo title'
        path = self.root / 'deck.pptx'
        deck.save(path)
        self.assertIn('Demo title', read_document_text(path))

    def test_executor_exports_and_reports_missing_source_as_failure(self):
        from backend.executor.action_executor import ActionExecutor
        executor = ActionExecutor(None, None, None, 'test')
        result = asyncio.run(executor._tool_document_to_word({'source': str(self.pdf), 'destination': str(self.root / 'out.docx')}))
        self.assertTrue(result.startswith('Verified:'), result)
        result = asyncio.run(executor._tool_document_to_word({'source': str(self.root / 'missing.pdf'), 'destination': str(self.root / 'bad.docx')}))
        self.assertTrue(result.startswith('Failed:'), result)

    def test_upload_decodes_filename_and_prepares_real_pdf_context(self):
        from starlette.requests import Request
        from backend.main import upload_attachment, prepare_task_attachments
        async def receive():
            return {'type': 'http.request', 'body': self.pdf.read_bytes(), 'more_body': False}
        request = Request({'type': 'http', 'headers': [(b'x-file-name', b'Demo%20Resume.pdf')]}, receive)
        with patch('backend.config.APP_DATA_DIR', self.root):
            metadata = asyncio.run(upload_attachment(request))
            self.assertEqual(metadata['name'], 'Demo Resume.pdf')
            context, images = prepare_task_attachments([metadata])
            self.assertIn('Skills: Python and SQL', context)
            self.assertEqual(images, [])
            with self.assertRaisesRegex(ValueError, 'outside'):
                prepare_task_attachments([{'path': str(self.pdf)}])

    def test_desktop_file_reader_uses_pdf_extraction(self):
        from backend.automation.desktop import DesktopAutomation
        desktop = DesktopAutomation.__new__(DesktopAutomation)
        text = asyncio.run(desktop.read_file(str(self.pdf)))
        self.assertIn('Skills: Python and SQL', text)
        missing = asyncio.run(desktop.read_file(str(self.root / 'missing.pdf')))
        self.assertTrue(missing.startswith('Failed to read file:'))


if __name__ == '__main__':
    unittest.main()
