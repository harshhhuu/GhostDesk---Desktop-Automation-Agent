# 👻 GhostDesk — Capstone Project Development Summary
**Autonomous AI Desktop & Browser Automation Agent**  
*NMIMS MCA Capstone Project | Team Progress Report*

---

## 🎯 Executive Overview

GhostDesk has evolved from a basic UI prototype into a **fully autonomous, end-to-end computer control AI agent**. It bridges multimodal Large Language Models (LLMs) with native Windows operating system APIs, Microsoft Office COM automation, and live browser control.

Users can issue high-level, natural language instructions (e.g., *"Create an IEEE research paper in Word"*, *"Design all slides in my PowerPoint presentation"*, *"Search flights on MakeMyTrip"*, or *"Organize my Downloads folder"*), and GhostDesk autonomously **plans, executes, visually verifies, and presents the output** live on the user's screen.

---

## 🏗️ Architecture & Milestone Breakdown

### Phase 1: Frontend & Electron Core
- **Desktop Application Shell**: Built using **Electron 28 + React 18 + TypeScript + Vite**.
- **Modern UI / UX**: Glassmorphic dark-mode interface with custom titlebars, sidebar navigation, dynamic message bubbles, markdown rendering, and live preview viewports.
- **Bi-Directional Communication**: Custom WebSocket & IPC architecture streaming real-time step status (`in_progress`, `completed`, `failed`), screenshots, and logs from backend to frontend.
- **Persistent Settings**: Multi-layer configuration storage (IPC + SQLite + REST) for API keys and safety preferences.

---

### Phase 2: AI Agent Foundation & Live Browser Automation
- **Model-Agnostic LLM Provider**: Integrated Gemini 2.5 / Flash and OpenRouter models with JSON schema output enforcement.
- **Cognitive Task Planner**: Translates user prompts into a deterministic, multi-step dependency graph with verification criteria.
- **Headful & Persistent Browser Automation**:
  - Playwright integration using persistent Google Chrome profiles (`browser_profile/`) preserving all user logins, cookies, and active sessions.
  - **CDP Auto-Connect**: Automatically connects to the user's already-open Google Chrome instance via DevTools Protocol (`port 9222`) so users don't need to log in again.
  - Keeps browser sessions alive across multiple turns for interactive follow-up tasks.
- **DOM-First Action Executor**: Implements the **Plan → Execute → Verify** loop, prioritizing DOM inspection (~50ms) for high speed and falling back to visual verification when required.

---

### Phase 3: Full Computer Control (Desktop, OS & Office Automation)
GhostDesk now features a unified engine with **38 built-in tools** across 4 primary domains:

```
                               ┌───────────────────────────┐
                               │     GhostDesk Agent       │
                               │   (LLM Task Planner)      │
                               └─────────────┬─────────────┘
                                             │
               ┌─────────────────────────────┼────────────────────────────┐
               ▼                             ▼                            ▼
      🌐 Browser Tools (20)        💻 Desktop Tools (9)          📁 File & System Tools (9)
    - Navigate / Click / Type   - Open / Close Applications   - File Create / Read / Move
    - Multi-Tab Management      - Open Folder in Explorer     - Directory Listing
    - Dropdowns & Checkboxes    - Window Focus & Listing      - PowerShell Commands
    - File Upload & Download    - Screen Click & Coordinates  - Python Script Engine
    - Keyboard Combos & Hover   - Desktop Typing & Hotkeys    - Clipboard Get & Set
    - History Navigation        - Full Desktop Screenshots    - OneDrive Path Resolver
```

#### Key Highlights of Phase 3:
1. **Direct Microsoft Office Automation**:
   - Integrated native Python libraries (`python-pptx`, `python-docx`, `openpyxl`, `win32com.client`).
   - Generates and modifies PowerPoint presentations, IEEE Word documents, and Excel spreadsheets programmatically.
2. **Native Windows Shell Execution (`os.startfile`)**:
   - Launches apps (Notepad, Word, PowerPoint, Excel, File Explorer) **visibly on screen** in the foreground rather than silent background processes.
3. **OneDrive & Dynamic Path Resolution**:
   - Intelligently handles Windows OneDrive redirection for `Desktop`, `Documents`, and `Downloads` using directory junctions and system path resolution.
4. **Safety Filter & Guardrails**:
   - Built-in blocklist protecting against destructive operations (`format c:`, `diskpart`, `rmdir /s /q c:`) while allowing legitimate document formatting (`IEEE format`).

---

## 🛠️ Complete Toolset Inventory (38 Tools)

| Category | Available Tools |
|---|---|
| **Browser (20)** | `navigate`, `click`, `type`, `extract_text`, `screenshot`, `scroll`, `wait`, `keyboard`, `keyboard_combo`, `select_option`, `check_checkbox`, `upload_file`, `download_file`, `new_tab`, `switch_tab`, `close_tab`, `hover`, `drag_drop`, `go_back`, `go_forward` |
| **Desktop Apps (9)** | `open_app`, `open_folder`, `close_app`, `focus_window`, `list_windows`, `desktop_click`, `desktop_type`, `desktop_hotkey`, `desktop_screenshot` |
| **File & System (9)** | `file_create`, `file_read`, `file_move`, `file_delete`, `file_list`, `run_command`, `run_python`, `clipboard_get`, `clipboard_set` |

---

## 🧪 Validated Use Cases (Live Tested)

1. **Research & Documentation**:
   - *"Create an IEEE formatted research paper template in Word for GhostDesk"* → Generates `.docx` with Abstract, Keywords, and Sections I–VI, saving to Desktop and launching in Word.
2. **Presentation Design**:
   - *"Create a 10-slide presentation on AI Automation and open it in PowerPoint"* → Builds `.pptx` deck, applies layout styling, and opens live in PowerPoint.
   - *"Apply modern dark theme to open Capstone presentation"* → Formats background RGB and font colors across 13 slides in real time.
3. **Desktop & File Management**:
   - *"Open my Downloads folder and list all files"* → Opens File Explorer on screen and displays structured directory listing in chat.
   - *"Open Notepad and type meeting notes"* → Launches Notepad, focuses window, and types text via clipboard/pyautogui.
4. **Web Automation**:
   - *"Search for headphones on Amazon and extract top results"* → Navigates in live Chrome session, extracts product details, and streams summary.

---

## 📦 Key Codebase Files

- `backend/main.py`: FastAPI server, WebSocket orchestrator, browser singleton manager.
- `backend/planner/task_planner.py`: Multi-domain cognitive planning system prompt and JSON parser.
- `backend/executor/action_executor.py`: Unified tool router, step verification, and error handler.
- `backend/automation/browser.py`: Playwright browser controller with CDP attachment.
- `backend/automation/desktop.py`: Windows desktop automation, COM integration, file system, and shell engine.
- `src/components/`: React frontend (Chat, LiveView, Tasks, Tools, Settings).
- `electron/`: Electron main and preload bridge scripts.

---

*Repository is up-to-date on GitHub branch `test`.*
