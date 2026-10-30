# GhostDesk guided workflows

Restart the backend and desktop app after installing `backend/requirements.txt`. Native Word and Excel must be installed for visible Office execution. The new tools can be selected through chat; no Gmail API key is required.

## Samples and prompts

Run `python -m demo.create_workflow_samples` from the repository to generate synthetic fixtures in `demo/workflows`. The examples below use the current checkout location; change paths if you move the repository.

### 1. Certificates and optional distribution

> Generate certificates for Present participants in `D:\NMIMS - MCA\Capstone Project\ghostdesk\demo\workflows\attendance.xlsx`, using `D:\NMIMS - MCA\Capstone Project\ghostdesk\demo\workflows\certificate_template.docx`. Workshop: GhostDesk Demonstration. Date: October 30, 2026. Save outputs under `D:\test\jury-certificates`. Do not email them yet.

The workflow creates a unique output folder containing one DOCX and verified PDF per eligible recipient, a JSON manifest, and `distribution.xlsx`. It opens PDFs and the final tracking workbook. Templates support `{{Name}}` and any other spreadsheet column or provided field in normal paragraphs, tables, headers, and footers. Tokens split across Word formatting runs are supported. Text boxes and arbitrary graphics are not supported. Name, Email, and Attendance columns are required; only Present rows are processed. Status=Sent carries into the distribution workbook. Absent and duplicate rows are recorded as excluded.

For sending, replace the sample addresses with intended test recipients. Close the distribution workbook to avoid an Excel file lock, then ask:

> Send the certificates listed in `<actual output folder>\distribution.xlsx` individually. Subject: Workshop participation certificate. Body: Dear {{Name}}, Thank you for attending the workshop. Your certificate is attached. Regards, Harsh.

The `Attachment` column supplies each PDF. Review the entire recipient-to-attachment mapping before approving. To generate and distribute in one task, request both and provide the exact subject/body in the initial prompt. Sending remains gated by the same campaign preview. The sender and PDF digest are checked, and confirmed/uncertain send attempts are journaled. Status writeback is enabled for generated distributions; standalone campaigns can request `update_tracking: true`. File locks are reported rather than overriding an open workbook. No inbox-delivery claim is made.

### 2. Invoice PDF to Excel dashboard

> Analyze all invoices in `D:\NMIMS - MCA\Capstone Project\ghostdesk\demo\workflows\invoices`. Extract vendor, invoice number, date, currency, subtotal, tax, and total. Create an Excel dashboard under `D:\test\jury-invoices` and flag anything inconsistent.

The sample has three synthetic invoices: two valid INR invoices totaling 1,770 and one deliberately incorrect total. Outputs include:

- `expenses.xlsx`: extracted rows, highlighted review issues, raw source text, and charts of validated totals by vendor and currency.
- `extraction.json`: source evidence and validation issues.

Straightforward labeled invoices work without a model call. Other selectable-text layouts use model extraction with exact-source evidence checks. Missing fields, ambiguous dates/numeric formats, duplicate invoice numbers, and arithmetic mismatches require review and are excluded from totals. Currency totals are never mixed. Scanned PDFs are flagged for OCR/manual review; OCR is not implemented in this release. Limits: 100 PDFs, 25 MB/file, 50 pages/file. This is document extraction, not financial advice or an accounting-system posting operation.

### 3. Demonstrate one browser form and replay

> Record the form at `file:///D:/NMIMS%20-%20MCA/Capstone%20Project/ghostdesk/demo/workflows/registration.html` and repeat it using `D:\NMIMS - MCA\Capstone Project\ghostdesk\demo\workflows\form_rows.xlsx`.

1. The local demo form opens. Type a sample name/email, select a department, toggle Confirmed, and click Register once. The recording intercepts standard form submission and stores selectors/types, not the sample values.
2. Return to GhostDesk and click **Finish recording**.
3. Map Name, Email, Department, and Confirmed to their spreadsheet columns. Review all rows.
4. Start with **Run fill-only rehearsal**, or enable submission and provide `#success` as the success selector for this local form. Click **Approve submissions**.
5. Watch each row fill and verify. Actual submissions to this fixture stay only in browser local storage; no network requests are made.

The output folder contains reusable `recipe.json` and `results.json`. To reuse:

> Replay `<output folder>\recipe.json` with `<spreadsheet path>`.

Every replay requires review again. Confirmed and uncertain submissions are excluded using a persistent journal. If confirmation is missing, execution stops and remaining rows are not attempted. Use a newly visible success element; a permanently visible page heading is not a valid confirmation. Fill-only rehearsal does not click Submit.

Scope: standard inputs, text areas, single-select dropdowns, and checkboxes on one stable page. No passwords, OTP/payment fields, file uploads, radio groups, iframes, arbitrary desktop actions, or multi-page flows. Custom JavaScript buttons may not be intercepted by the teaching recorder; demonstrate only on an authorized standard form. A selector or field-type change stops replay. A lost initiating WebSocket cancels its task.

## Validation performed

- Real Word export on synthetic fixtures: two PDFs verified to contain the correct names.
- Actual text-PDF extraction, Excel workbook generation, chart creation, and inconsistent-total exclusion.
- Local Chromium recording, mapping, submission confirmation, saved recipe replay, and duplicate exclusion.
- Local Gmail-shaped DOM fixture: PDF upload, approval, confirmation handling, status writeback, and repeat exclusion.
- Unit checks for placeholder replacement, sensitive fields, invalid mappings/data, source evidence, and approval tokens.

No real Gmail messages or external registrations were sent during implementation. Real Gmail layout compatibility and the specific external form still need a supervised rehearsal with intended test recipients/data. Output journals are local and ignored by Git.
