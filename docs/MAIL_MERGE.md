# Visible Excel to Gmail demo

This implementation uses Gmail in Chrome, not Gmail API. No OAuth/API credentials are required. Open the intended Gmail account in English before running it. Gmail's changing interface and account restrictions can block automation; live sending has not been rehearsed by the coding agent.

1. Restart the backend and Electron app.
2. Open `contacts.xlsx` on your Desktop. It contains eight demo addresses. Replace addresses with intended recipients; demo domains disable the send button. Mark the two previously emailed people `Sent` in the Status column (or `Skip` to exclude a row).
3. Use this prompt:

   Read contacts.xlsx from my Desktop and send an individual email to each eligible person. Subject: MCA Department Meeting — November 5. Body: Dear {{Name}}, You are invited to the MCA department meeting on November 5 at 3 PM in Room 204. Please confirm your attendance. Regards, Harsh Makwana.

4. Review the sender, all recipients, personalized subjects and bodies, and skipped rows. Click **Approve and send** once. Approval expires after ten minutes.
5. Watch Gmail compose and send sequentially, with notch progress and screenshots. Use Stop to cancel. Do not manually edit Gmail while the campaign runs.

The campaign stops on the first failure; remaining recipients are not attempted. If Send was clicked but Gmail's confirmation was not observed, the result is **uncertain**, not sent. Check Gmail Sent manually before any retry. A persistent local `mail_merge.db` journal excludes confirmed or uncertain submissions for the same sender, recipient, subject, and body. Changing content creates a new message, so review the next preview carefully. It never guarantees inbox delivery.

The current version accepts an explicit subject/body; it does not automatically infer which previous sent email should serve as the template. It does not send attachments or implement Gmail API mode. Personalization accepts workbook column names inside `{{...}}`, plus `[Name]` syntax.

Validation run during implementation: workbook validation tests, Python compilation, TypeScript checks, and production build. No real emails sent.
