"""Document extraction and local conversation attachment memory (24 hours)."""
import hashlib
import json
import time
from pathlib import Path

TTL_SECONDS = 24 * 60 * 60


def _join_text(parts, limit):
    # Bound extracted output too: small compressed Office files can contain huge data.
    maximum = limit if limit is not None else 1_000_000
    collected, count = [], 0
    for part in parts:
        count += len(part) + 1
        if count > maximum:
            if limit is None:
                raise ValueError('Document text exceeds the export limit. Split the source into smaller documents.')
            collected.append(part[:max(0, maximum - sum(len(p) + 1 for p in collected))])
            return '\n'.join(collected) + '\n[Text truncated; remaining content was not extracted.]'
        collected.append(part)
    return '\n'.join(collected)


def read_document_text(path, limit=30000):
    path = Path(path).expanduser()
    if not path.is_file():
        raise ValueError(f"Source file is missing: {path.name}. Please attach it again.")
    if path.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("Source file exceeds the 20 MB limit.")
    suffix = path.suffix.lower()
    if suffix == '.pdf':
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        text = _join_text((page.extract_text() or '' for page in reader.pages), limit)
    elif suffix == '.docx':
        from docx import Document
        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs]
        parts.extend(' | '.join(c.text for c in row.cells) for t in doc.tables for row in t.rows)
        text = _join_text(parts, limit)
    elif suffix in {'.xlsx', '.xlsm'}:
        from openpyxl import load_workbook
        book = load_workbook(str(path), read_only=True, data_only=True)
        try:
            def rows():
                for sheet in book.worksheets:
                    yield f'Sheet: {sheet.title}'
                    for row in sheet.iter_rows(values_only=True):
                        yield ' | '.join(str(v) if v is not None else '' for v in row)
            text = _join_text(rows(), limit)
        finally:
            book.close()
    elif suffix == '.pptx':
        from pptx import Presentation
        text = _join_text((
            f'Slide {i}: ' + '\n'.join(s.text for s in slide.shapes if getattr(s, 'has_text_frame', False))
            for i, slide in enumerate(Presentation(str(path)).slides, 1)
        ), limit)
    elif suffix in {'.txt', '.md', '.csv', '.json', '.log'}:
        with path.open(encoding='utf-8-sig', errors='replace') as stream:
            text = _join_text((line.rstrip('\n') for line in stream), limit)
    else:
        raise ValueError(f'Cannot extract text from {suffix}. Image files require visual analysis.')
    if not text.strip():
        raise ValueError('No readable text was extracted. For a scanned PDF, attach page images or an OCR/text version. No document was generated.')
    if limit is not None and len(text) > limit:
        return text[:limit] + '\n[Text truncated; read the source in sections for remaining details.]'
    return text


def conversation_files(root, conversation_id, files=None):
    """Persist only file metadata; source content stays in the local attachments folder."""
    if not conversation_id:
        return files or []
    folder = Path(root) / 'conversation_attachment_context'
    key = hashlib.sha256(conversation_id.encode()).hexdigest()
    cache = folder / f'{key}.json'
    if files is not None:
        folder.mkdir(parents=True, exist_ok=True)
        pending = cache.with_suffix('.tmp')
        pending.write_text(json.dumps({'created': time.time(), 'files': files}), encoding='utf-8')
        pending.replace(cache)
        return files
    if not cache.exists():
        return []
    data = json.loads(cache.read_text(encoding='utf-8'))
    if time.time() - data['created'] > TTL_SECONDS:
        return []
    return data['files']


def document_to_word(source, destination):
    """Export actual extracted text, refusing missing content and accidental overwrites."""
    from docx import Document
    text = read_document_text(source, limit=None)
    output = Path(destination).expanduser()
    if output.suffix.lower() != '.docx':
        raise ValueError('Destination must be a .docx file.')
    if output.exists():
        raise ValueError('Destination already exists; choose a new filename to preserve it.')
    output.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    # Reserve the destination exclusively so concurrent exports cannot overwrite it.
    with output.open('xb') as stream:
        doc.save(stream)
    actual = '\n'.join(p.text for p in Document(str(output)).paragraphs)
    if actual != '\n'.join(text.splitlines()):
        raise ValueError('Word content verification failed.')
    return str(output.resolve())
