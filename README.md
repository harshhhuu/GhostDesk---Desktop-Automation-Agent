<div align="center">
  <img src="docs/ghostdesk-banner.svg" alt="GhostDesk — Desktop AI, With You in Control" width="100%" />
  <br /><br />
  <a href="https://github.com/harshhhuu/GhostDesk---Desktop-Automation-Agent/actions/workflows/ci.yml">
    <img src="https://github.com/harshhhuu/GhostDesk---Desktop-Automation-Agent/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI Build" />
  </a>
  <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-6E59CF?logo=windows&logoColor=white" alt="Windows 10/11" />
  <img src="https://img.shields.io/badge/Electron-43-47848F?logo=electron&logoColor=white" alt="Electron 43" />
  <img src="https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white" alt="React 19" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/License-MIT-22C55E" alt="MIT License" />
  <br /><br />
  <strong>Your autonomous AI coworker for Windows.</strong><br />
  GhostDesk turns plain-language requests into visible, verifiable browser and desktop workflows — with human-in-the-loop guardrails built in.
  <br /><br />
  <a href="#capabilities">Capabilities</a> ·
  <a href="#tech-stack">Tech Stack</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#tool-inventory-43-tools">Tool Inventory</a> ·
  <a href="#getting-started">Getting Started</a> ·
  <a href="docs/GUIDED_WORKFLOWS.md">Workflow Guide</a> ·
  <a href="CONTRIBUTING.md">Contributing</a>
</div>

---

## Table of Contents

- [Overview](#overview)
- [Capabilities](#capabilities)
- [Tech Stack](#tech-stack)
- [Architecture](#architecture)
- [Tool Inventory (43 Tools)](#tool-inventory-43-tools)
- [Getting Started](#getting-started)
- [Guided Workflows & Demo Fixtures](#guided-workflows--demo-fixtures)
- [Backend API & WebSocket](#backend-api--websocket)
- [Project Structure](#project-structure)
- [Development, Testing & CI](#development-testing--ci)
- [Safety & Guardrails](#safety--guardrails)
- [Contributing & License](#contributing--license)

---

## Overview

**GhostDesk** is a Windows desktop application built with **Electron**, **React 19**, and a local **FastAPI** automation engine. Describe a task in natural language, inspect the generated execution plan, attach local files (PDF, Office docs, CSV, images), watch live progress from the **Floating Desktop Notch** or **Live View**, and review sensitive actions before anything irreversible happens.

> **Safety First:** GhostDesk interacts with real applications, local files, and your browser session. Destructive file operations, password fields, checkout/payment pages, form submissions, and email dispatches include explicit review checkpoints.

---

## Capabilities

| Area | What GhostDesk Does |
| --- | --- |
| **Cognitive Task Planner** | Converts natural-language commands into structured JSON step plans (`backend/planner/task_planner.py`) using Gemini with conversation memory, attachment context, and active desktop window awareness. |
| **Plan → Execute → Verify Loop** | Executes steps sequentially (`backend/executor/action_executor.py`) with DOM-first verification, COM property checks for Office files, and conservative end-of-task visual verification. |
| **Real Chrome & Playwright** | Connects to your signed-in Chrome tabs via CDP (`/api/browser/connect`) or launches an isolated Playwright browser (`backend/automation/browser.py`). |
| **Windows & Office COM** | Automates native Windows apps (Notepad, Paint sketching/flood-fill, File Explorer) and verifies Microsoft Word, Excel, and PowerPoint edits via Office COM (`pywin32` / `comtypes`). |
| **Guided Business Workflows** | End-to-end pipelines for **Excel → Gmail Mail Merge**, **Certificate Generation**, **Invoice Extraction**, and **Recorded Web Form Replay**. |
| **Floating Desktop Notch** | Always-on-top frameless Electron capsule (`electron/main.ts`, `src/components/Notch/DesktopNotch.tsx`) showing live step progress, status, and expandable mini-preview across workspaces. |
| **Live View & Task History** | Real-time desktop frame streaming (`/api/screen/live`), searchable/filterable **Task History** with step timelines, and **Tools Manager** explorer. |
| **Local-First Persistence** | Stores settings, task runs, conversations, and mail-merge state in local SQLite (`backend/db/database.py`, `backend/db/schema.sql`), with optional Firebase Google sign-in or Guest mode. |

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Desktop Shell** | Electron 43, electron-vite 5, IPC Preload Bridge, Global Shortcut (`Ctrl+Shift+G`), Frameless Desktop Notch |
| **Frontend UI** | React 19, TypeScript, Zustand 5, Lucide Icons, `react-markdown` + `remark-gfm`, Firebase Auth |
| **Backend Server** | Python 3.10+, FastAPI, Uvicorn, WebSockets (`/ws`), Pydantic |
| **AI & Context** | `google-genai` (Gemini models), optional local Ollama fallback, `mss` + `Pillow` live screen context, `pypdf` |
| **Automation** | Playwright (Chromium / Chrome CDP), `pyautogui`, `uiautomation`, `pywin32`, `comtypes`, `openpyxl`, `python-docx`, `python-pptx` |
| **Database** | SQLite (`ghostdesk.db` / `mail_merge.db`) |

---

## Architecture

```mermaid
flowchart LR
    U[User] --> UI[Electron + React 19 App]
    U --> NOTCH[Floating Desktop Notch]
    UI <-->|WebSocket & REST · localhost:8765| API[FastAPI Backend]
    NOTCH <-->|WebSocket · localhost:8765| API
    API --> PLAN[Gemini Task Planner]
    API --> EXEC[ActionExecutor · Plan / Execute / Verify]
    EXEC --> BROWSER[Playwright / Chrome CDP]
    EXEC --> DESKTOP[Windows UI · Office COM · Paint]
    EXEC --> WF[Mail Merge · Certificates · Invoices · Forms]
    API --> DB[(Local SQLite · Conversations & Tasks)]
```

For a deeper breakdown of IPC, WebSocket events, and execution verification, see [`docs/architecture.md`](docs/architecture.md).

---

## Tool Inventory (43 Tools)

<details>
<summary><strong>Click to expand all 43 sandboxed tools across Browser, Desktop &amp; Office, and Files &amp; OS</strong></summary>

### Browser Tools (20)
`navigate` · `click` · `type` · `extract_text` · `screenshot` · `scroll` · `wait` · `keyboard` · `keyboard_combo` · `select_option` · `check_checkbox` · `upload_file` · `download_file` · `new_tab` · `switch_tab` · `close_tab` · `hover` · `drag_drop` · `go_back` · `go_forward`

### Desktop & Office Tools (13)
`open_app` · `open_folder` · `close_app` · `focus_window` · `list_windows` · `desktop_click` · `desktop_type` · `desktop_hotkey` · `desktop_screenshot` · `draw_shape` · `fill_color` · `word_format_document` · `office_automation`

### File, System & Campaign Tools (10)
`file_create` · `file_read` · `file_move` · `file_delete` · `file_list` · `run_command` · `run_python` · `clipboard_get` · `clipboard_set` · `bulk_email`

</details>

---

## Getting Started

GhostDesk targets **Windows 10 / 11** and requires **Node.js 20+**, **Python 3.10+**, and **Git**. Office COM workflows require Microsoft Word/Excel installed locally.

```powershell
# 1. Clone the repository
git clone https://github.com/harshhhuu/GhostDesk---Desktop-Automation-Agent.git
cd GhostDesk---Desktop-Automation-Agent

# 2. Install frontend dependencies
npm ci

# 3. Create and activate the Python virtual environment
py -3 -m venv backend/.venv
.\backend\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt

# 4. Launch GhostDesk (Electron + Vite + FastAPI backend)
npm run dev
```

The Electron process spawns the Python backend using `python` from `PATH`, so keep `backend/.venv` activated when running `npm run dev`. On first launch, open **Settings** in the sidebar to configure your **Gemini API key** and choose a **Browser session**. Select **Current Chrome session** to attach and choose a tab in chat, or **Isolated GhostDesk browser** to keep separate logins. Never commit API keys or `.db` files.

---

## Guided Workflows & Demo Fixtures

Ready-to-run sample files and step-by-step prompts are documented in [`docs/GUIDED_WORKFLOWS.md`](docs/GUIDED_WORKFLOWS.md) and [`docs/MAIL_MERGE.md`](docs/MAIL_MERGE.md):

1. **Certificate Generation** (`backend/automation/certificates.py`) — Merge `demo/workflows/attendance.xlsx` with `demo/workflows/certificate_template.docx` into PDFs.
2. **Invoice Extraction** (`backend/automation/invoice_workflow.py`) — Extract structured fields from `demo/workflows/invoices/` into an Excel review workbook.
3. **Guided Form Replay** (`backend/automation/form_workflow.py`) — Record a web form once on `demo/workflows/registration.html`, map columns from `demo/workflows/form_rows.xlsx`, and run a fill-only rehearsal or verified submission.
4. **Excel → Gmail Mail Merge** (`backend/automation/mail_merge.py` & `bulk_email`) — Validate recipients from `demo/contacts.xlsx`, preview every personalized message in-app (`MailCampaign.tsx`), and dispatch with per-row tracking.

---

## Backend API & WebSocket

The local FastAPI server (`backend/main.py`) runs on `http://127.0.0.1:8765` and exposes:

| Endpoint / Channel | Purpose |
| --- | --- |
| `WS /ws` | Real-time task lifecycle (`task:start`, `task:thinking`, `task:plan`, `task:step:start`, `task:step:done`, `task:complete`, `task:cancel`, `mail:approve`, `workflow:respond`). |
| `POST /api/command` | Submit a command over HTTP. |
| `POST /api/attachments` · `DELETE /api/attachments/{id}` | Upload/remove task attachments (PDF, Office, CSV, JSON, images). |
| `POST /api/browser/connect` · `GET /api/browser/tabs` · `POST /api/browser/tabs/select` | Attach to a live Chrome CDP session and select the active target tab. |
| `GET /api/screen/live` | Capture current foreground app, window title, and desktop screenshot for Live View. |
| `GET /api/tasks` | Retrieve persisted task execution history. |
| `GET / POST /api/settings/all` · `GET /api/chrome/profiles` | Persist API keys, model selection, safety toggles, and detect Chrome profiles. |
| `POST / GET / PUT / DELETE /api/conversations/...` | Manage per-user conversation threads and message history. |
| `GET /health` | Backend health check. |

---

## Project Structure

```text
GhostDesk---Desktop-Automation-Agent/
├── .github/
│   ├── workflows/ci.yml              # Windows CI: TypeScript check + Electron Vite build
│   ├── pull_request_template.md      # PR checklist & verification template
│   └── CODEOWNERS
├── electron/
│   ├── main.ts                       # Main window, frameless Desktop Notch window, IPC handlers
│   ├── preload.ts                    # Context-isolated electronAPI bridge
│   └── python-bridge.ts              # FastAPI subprocess lifecycle manager
├── src/
│   ├── components/
│   │   ├── Auth/                     # Google Sign-In & Guest onboarding
│   │   ├── Chat/                     # ChatView, InputBar, MessageBubble, MailCampaign, WorkflowReview
│   │   ├── LiveView/                 # Real-time desktop & execution stream monitor
│   │   ├── Notch/                    # Always-on-top DesktopNotch pill & expanded live card
│   │   ├── Settings/                 # Model, Chrome profile, and safety guardrail toggles
│   │   ├── Sidebar/                  # Navigation, searchable chat history, agent status
│   │   ├── Tasks/                    # Filterable Task History & step timeline cards
│   │   ├── Tools/                    # 43-tool capability explorer
│   │   └── ui/                       # Global Toast notification system
│   ├── hooks/useWebSocket.ts         # Shared WebSocket client for Main & Notch windows
│   └── stores/                       # Zustand appStore & TypeScript definitions
├── backend/
│   ├── automation/                   # Browser, Desktop/Paint, Certificates, Invoices, Forms, Mail Merge
│   ├── context/screen_context.py     # Active window & live screenshot capture
│   ├── db/                           # SQLite schema & persistence helpers
│   ├── executor/action_executor.py   # Plan -> Execute -> Verify loop + Office COM verification
│   ├── llm/provider.py               # Gemini & Ollama provider abstraction
│   ├── planner/task_planner.py       # Natural language -> JSON TaskPlan generator
│   ├── tests/                        # Pytest suite (workflows, mail merge, attachments)
│   ├── main.py                       # FastAPI app, REST routes, WebSocket hub
│   └── requirements.txt
├── demo/                             # Synthetic Excel/Word/PDF/HTML fixtures for demos & tests
└── docs/                             # Architecture, workflow guides, banner SVG, project docs
```

---

## Development, Testing & CI

```powershell
# Run in development (Electron + Vite + FastAPI)
npm run dev

# Build production bundles (main, preload, renderer)
npm run build

# Strict TypeScript check
npx tsc --noEmit -p tsconfig.web.json

# Package Windows installer via electron-builder
npm run package

# Run backend pytest suite (with backend/.venv activated)
python -m pip install pytest
python -m pytest backend/tests
```

Every pull request targeting `main` or `test` runs `.github/workflows/ci.yml` on `windows-latest` (`npm ci`, `npx tsc --noEmit -p tsconfig.web.json`, `npm run build`).

---

## Safety & Guardrails

- **Email & Bulk Campaign Review:** Pauses before sending (`ask_before_email`) and displays every recipient and personalized draft for explicit approval.
- **Payment Boundary Protection:** Automatically stops before final payment/checkout submissions on booking and shopping sites.
- **Credential & File Guardrails:** Blocks automated password entry (`no_auto_password`) and confirms destructive file deletions (`confirm_delete`).
- **Honest Verification:** Reports partial or inconclusive outcomes transparently rather than marking unverified steps as complete.

---

## Windows review build

Run `npm ci` and `npm run package` on Windows x64 with Node.js and Python 3.12. The packaging script freezes the backend in an isolated environment and writes `website/downloads/GhostDesk-Windows-x64.zip`. Extract the whole archive and launch `GhostDesk.exe`. The portable package includes Electron and Python. Browser automation uses an installed copy of Chrome.

Open `website/index.html` for the local download page. In the app, choose **Ask** for questions about attachments and recent conversation history, or **Act** for desktop workflows. **Ctrl+K** searches conversation titles. Configure a model provider in Settings or use the local Ollama fallback.

After local review and the public GitHub release, create the GhostDesk SaaS walkthrough in Higgsfield.

## Contributing & License

Contributions are welcome! Please read [`CONTRIBUTING.md`](CONTRIBUTING.md) before opening a pull request.

Licensed under the **MIT License** (`package.json`).
