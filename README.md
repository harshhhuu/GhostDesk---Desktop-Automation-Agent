<div align="center">
  <img src="website/brand/ghostdesk.png" width="80" alt="" />
  <h1>GhostDesk for Windows</h1>
  <p>Ask questions about your files or give GhostDesk a task to carry out on your desktop.</p>
  <p><strong>v0.1.0 · Windows x64 · Portable ZIP · Draft release</strong></p>
  <a href="#getting-started">Getting started</a> ·
  <a href="#try-an-invoice">Try an invoice</a> ·
  <a href="#workflows">Workflows</a> ·
  <a href="#development">Development</a> ·
  <a href="#windows-package-and-website">Packaging</a>
</div>

![GhostDesk answering a question about a document in the desktop app](website/screenshots/ask.png)

## Getting started

The v0.1.0 Windows package is in review. If you have the review ZIP, extract the **entire archive** and open `GhostDesk/GhostDesk.exe`. The package includes Electron and the Python service. You can also [run the app from source](#development).

1. Choose **Continue as Guest** to start immediately, or **Continue with Google** to choose an account in your default browser and return to GhostDesk.
2. Open **Settings**. Enter a Gemini API key and select a model, or leave the key blank and choose **Ollama (Local — Offline)** with Ollama running locally. The default local model is `llama3.2`. If needed, install it with `ollama pull llama3.2`.
3. Click **Save Settings**, open **New Chat**, and choose a mode above the message box.

| Mode | What happens when you send a message |
| --- | --- |
| **Ask a question** | The model answers using your message, recent conversation, and attached material. This path skips desktop and browser automation. |
| **Act with tools** | GhostDesk can plan and run steps in applications, files, and browser tabs. Follow progress in **Live View** or the floating desktop notch. |

## Try an invoice

Download the [sample invoice](demo/workflows/invoices/invoice-3.pdf) or use the copy in your checkout.

**Ask a question** — Attach the PDF with the paperclip or drag it into the composer. Send this prompt, then check the answer against the original.

> Who issued this invoice, and what is the total including currency?

**Act with tools** — Copy the full path to the [sample invoice folder](demo/workflows/invoices) on your computer and substitute it for the placeholder below.

> Extract the invoices in `<full path to invoices>` into an Excel workbook. Flag any totals that need review and group the validated totals by currency.

Open the workbook and compare a row with its source PDF. The invoice workflow flags scanned documents for manual review. It currently requires selectable text for extraction.

The chat composer accepts **up to five files per message, 20 MB each**. Supported extensions are `.pdf`, `.docx`, `.xlsx`, `.xlsm`, `.pptx`, `.csv`, `.txt`, `.md`, `.json`, `.png`, `.jpg`, `.jpeg`, and `.webp`. Image interpretation depends on the selected model.

## Workflows

| Task | Start with | Review |
| --- | --- | --- |
| Generate certificates | [Attendance sheet](demo/workflows/attendance.xlsx) and [Word template](demo/workflows/certificate_template.docx) | Participant names and generated PDFs before distribution |
| Reconcile invoices | [Three sample PDFs](demo/workflows/invoices) | Extracted fields, duplicate numbers, arithmetic discrepancies, and currency totals |
| Repeat a web form | [Practice form](demo/workflows/registration.html) and [sample rows](demo/workflows/form_rows.xlsx) | Recorded field mappings and a fill-only rehearsal before submission |
| Personalize Gmail drafts | [Sample contacts](demo/contacts.xlsx) | Recipients, message previews, and attachments before approving a send |

See the [guided walkthroughs](docs/GUIDED_WORKFLOWS.md) and [mail merge guide](docs/MAIL_MERGE.md). Replace the example file paths with your own. Native Office automation requires the corresponding Microsoft Office desktop applications.

### Choose a browser session

Install Chrome for browser workflows. Choose **Settings → Browser session**, save the setting, and select **Act with tools → Connect browser** in chat.

- **Current Chrome session** attaches to a Chrome session where you enabled remote debugging. Approve the connection in Chrome, then choose the intended tab in GhostDesk.
- **Isolated GhostDesk browser** opens a separate persistent browser profile. Sign in there if the workflow needs an account.

### Find your work

| Shortcut | Action |
| --- | --- |
| `Ctrl+Shift+G` | Bring GhostDesk forward and focus the composer |
| `Ctrl+K` | Search conversation titles |
| `Enter` / `Shift+Enter` | Send a message / insert a line break |
| `Esc` | Request cancellation of a running task |

| Task history | Tool library |
| --- | --- |
| [![Completed task and saved result](website/screenshots/history.png)](website/screenshots/history.png) | [![Searchable desktop and browser tools](website/screenshots/tools.png)](website/screenshots/tools.png) |

### Data and permissions

The packaged app stores its database and local working files under `%APPDATA%\GhostDesk`. Chat history is saved on the device. The configured model provider receives the context needed for a request, which can include conversation excerpts, file contents, images, or desktop context. Guest mode controls sign-in. The provider setting determines where model requests go.

[Settings](website/screenshots/settings.png) includes controls for deletion confirmation, password entry, and email approval. Act mode can change real files and interact with signed-in tabs. Check the selected tab, output location, and recipients before proceeding.

## Development

Use Windows x64, Git, Node.js 22.12+ or 24, and Python 3.12. Run these commands in PowerShell.

```powershell
git clone https://github.com/harshhhuu/GhostDesk---Desktop-Automation-Agent.git
Set-Location GhostDesk---Desktop-Automation-Agent
npm ci
py -3.12 -m venv backend/.venv
.\backend\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
npm run dev
```

Keep the virtual environment active. Electron starts the backend using `python` from the current environment. The development command also builds the browser sign-in page.

### Checks

Run from the repository root with the Python environment active.

```powershell
python -m pip install pytest
python -m pytest backend/tests -q
npx tsc -b --pretty false
npm run build
npm run build:website
```

The [Windows CI workflow](.github/workflows/ci.yml) runs dependency installation, the web TypeScript check, and the Electron build on pull requests targeting `main` or `test`. Run the backend suite and website build locally as well.

## Windows package and website

After installing the dependencies above, run these commands on Windows x64.

```powershell
npm run package
npm run build:website
python -m http.server 4173 --bind 127.0.0.1 --directory website
```

Open [the local download page](http://127.0.0.1:4173/). The website includes a sample-driven demo, screenshots, and workflow guides. The demo uses example results. Use the desktop app to run a workflow on your files.

The [packaging script](scripts/package-windows.py) freezes the Python service with PyInstaller, builds the Electron app, and writes `website/downloads/GhostDesk-Windows-x64.zip`. The ZIP is excluded from Git, so a fresh checkout needs the packaging step before the local download works.

For a new release, check the version, displayed file size, and download link in [website/index.html](website/index.html). The `build` query value uses the first 12 hexadecimal characters of the archive's SHA-256 hash in lowercase. Verify the downloaded copy against the generated ZIP with `Get-FileHash` before publishing.

## Architecture

```mermaid
flowchart TD
    UI[Electron + React] <-->|REST and WebSocket| API[Local FastAPI service]
    API -->|Ask| Answer[Model response with conversation and file context]
    API -->|Act| Planner[Task planner]
    Planner --> Executor[Action executor]
    Executor --> Browser[Playwright and Chrome]
    Executor --> Desktop[Windows and Office]
    Executor --> Workflows[Invoices, certificates, forms and mail]
    API <--> DB[(SQLite)]
```

The [Electron bridge](electron/python-bridge.ts) manages the service on `127.0.0.1:8765`. Electron supplies a per-launch session header for desktop REST and WebSocket requests. Requests outside that session can return HTTP 403.

| Code | Responsibility |
| --- | --- |
| [electron/](electron/) and [src/browser-login.ts](src/browser-login.ts) | Main window, floating notch, IPC, and browser-based Google sign-in |
| [src/components/](src/components/) and [src/stores/](src/stores/) | React views, chat composer, and Zustand state |
| [backend/main.py](backend/main.py) | REST endpoints, WebSocket events, attachments, and Ask/Act routing |
| [backend/llm/](backend/llm/) and [backend/planner/](backend/planner/) | Gemini, Ollama fallback, and task planning |
| [backend/executor/](backend/executor/) and [backend/automation/](backend/automation/) | Tool execution, workflow handling, and result checks |
| [backend/db/](backend/db/) | SQLite schema and persistence |

<details>
<summary>Local API and WebSocket events</summary>

| Endpoint / Channel | Purpose |
| --- | --- |
| `WS /ws` | Real-time task lifecycle (`task:start`, `task:thinking`, `task:plan`, `task:step:start`, `task:step:done`, `task:complete`, `task:cancel`, `mail:approve`, `workflow:respond`). |
| `POST /api/command` | Submit a command over HTTP. |
| `POST /api/attachments` · `DELETE /api/attachments/{id}` | Upload/remove task attachments (PDF, Office, CSV, JSON, images). |
| `POST /api/browser/connect` · `GET /api/browser/tabs` · `POST /api/browser/tabs/select` | Connect the configured browser session, list open tabs, and select a target. |
| `GET /api/screen/live` | Capture current foreground app, window title, and desktop screenshot for Live View. |
| `GET /api/tasks` | Retrieve persisted task execution history. |
| `GET / POST /api/settings/all` · `GET /api/chrome/profiles` | Persist API keys, model selection, safety toggles, and browser session preferences. |
| `POST / GET / PUT / DELETE /api/conversations/...` | Manage per-user conversation threads and message history. |
| `GET /health` | Backend health check. |

</details>

<details>
<summary>Tool inventory</summary>

### Browser Tools (20)
`navigate` · `click` · `type` · `extract_text` · `screenshot` · `scroll` · `wait` · `keyboard` · `keyboard_combo` · `select_option` · `check_checkbox` · `upload_file` · `download_file` · `new_tab` · `switch_tab` · `close_tab` · `hover` · `drag_drop` · `go_back` · `go_forward`

### Desktop & Office Tools (13)
`open_app` · `open_folder` · `close_app` · `focus_window` · `list_windows` · `desktop_click` · `desktop_type` · `desktop_hotkey` · `desktop_screenshot` · `draw_shape` · `fill_color` · `word_format_document` · `office_automation`

### File, System & Campaign Tools (10)
`file_create` · `file_read` · `file_move` · `file_delete` · `file_list` · `run_command` · `run_python` · `clipboard_get` · `clipboard_set` · `bulk_email`

</details>

See the [architecture guide](docs/architecture.md) for more detail.

## Contributing and license

Read the [contribution guide](CONTRIBUTING.md) before opening a pull request. GhostDesk is distributed under the [MIT License](LICENSE).
