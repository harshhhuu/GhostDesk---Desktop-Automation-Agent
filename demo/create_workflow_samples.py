"""Create local, synthetic fixtures; never sends email or submits external forms."""
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt
from openpyxl import Workbook
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject


def write_pdf(path, lines):
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
    stream = DecodedStreamObject()
    escaped = [line.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)') for line in lines]
    stream.set_data(('BT /F1 13 Tf 50 740 Td ' + ' '.join(f'({line}) Tj 0 -26 Td' for line in escaped) + ' ET').encode('ascii'))
    page[NameObject('/Contents')] = writer._add_object(stream)
    writer.write(path)


def create_samples(directory):
    out = Path(directory)
    out.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    sheet = book.active
    sheet.append(['Name', 'Email', 'Department', 'Attendance'])
    for row in [('Demo One','one@example.com','MCA','Present'),('Demo Two','two@example.com','MCA','Present'),('Demo Three','three@example.com','MCA','Absent')]: sheet.append(row)
    book.save(out / 'attendance.xlsx')
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(11.7), Inches(8.3)
    doc.add_heading('DEMONSTRATION CERTIFICATE', 0)
    doc.add_paragraph('Synthetic workshop participation sample — not an institutional credential.')
    doc.add_paragraph('Presented to')
    name = doc.add_paragraph()
    name.add_run('{{Na').bold = True
    name.add_run('me}}').bold = True
    for run in name.runs: run.font.size = Pt(28)
    doc.add_paragraph('For participation in {{Workshop}} on {{Date}}.')
    doc.add_paragraph('Department: {{Department}}')
    doc.save(out / 'certificate_template.docx')
    invoices = out / 'invoices'
    invoices.mkdir(exist_ok=True)
    for index, (vendor, subtotal, tax, total) in enumerate([('Demo Supplies', '1000.00','180.00','1180.00'),('Demo Printing','500.00','90.00','590.00'),('Demo Review','200.00','36.00','999.00')], 1):
        write_pdf(invoices / f'invoice-{index}.pdf', ['SYNTHETIC INVOICE - DEMO ONLY', f'Vendor: {vendor}', f'Invoice Number: DEMO-{index:03d}', 'Date: 2026-10-30', 'Currency: INR', f'Subtotal: {subtotal}', f'Tax: {tax}', f'Total: {total}'])
    rows = Workbook()
    rows.active.append(['Name', 'Email', 'Department', 'Confirmed'])
    rows.active.append(['Demo One','one@example.com','MCA','Yes'])
    rows.active.append(['Demo Two','two@example.com','MBA','No'])
    rows.save(out / 'form_rows.xlsx')
    (out / 'registration.html').write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><title>GhostDesk local form rehearsal</title>
<style>body{font:18px system-ui;max-width:620px;margin:50px auto;background:#f6f4ff}form{background:white;padding:32px;border-radius:16px}label{display:block;margin:18px 0}input,select,button{padding:10px;font:inherit}#success{background:#d6f5df;padding:20px}</style>
<h1>Workshop registration — local demo</h1><p>This form sends no network requests. Submissions are stored only in this browser's local storage.</p>
<form id="registration"><label>Name <input id="name" name="name" required></label><label>Email <input id="email" name="email" type="email" required></label><label>Department <select id="department" name="department"><option value="MCA">MCA</option><option value="MBA">MBA</option></select></label><label><input id="confirmed" name="confirmed" type="checkbox">Confirmed</label><button id="submit" type="submit">Register</button></form>
<p id="success" hidden></p><script>document.querySelector('form').addEventListener('submit',e=>{e.preventDefault();const row=Object.fromEntries(new FormData(e.target));const rows=JSON.parse(localStorage.getItem('ghostdesk-demo-submissions')||'[]');rows.push(row);localStorage.setItem('ghostdesk-demo-submissions',JSON.stringify(rows));const s=document.querySelector('#success');s.hidden=false;s.textContent='Registration recorded locally for '+row.name;});</script></html>''', encoding='utf-8')
    return out

if __name__ == '__main__':
    root = create_samples(Path(__file__).resolve().parent / 'workflows')
    print(f'Samples created: {root}')
    print(f'Local form URL: {(root / "registration.html").as_uri()}')
