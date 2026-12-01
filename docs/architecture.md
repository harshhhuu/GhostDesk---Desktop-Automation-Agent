# GhostDesk architecture

GhostDesk is a Windows desktop application with an Electron shell, a React renderer, and a Python service. The renderer talks to the service over a local WebSocket; the Electron main process launches and stops the Python process.

## Runtime overview

```mermaid
flowchart TB
    subgraph Desktop[Electron desktop app]
      Main[Main process\nwindow · IPC · Python bridge]
      Preload[Preload\ncontext-isolated API]
      UI[React renderer\nchat · tasks · settings]
      Main --> Preload --> UI
    end
    UI <-->|WebSocket · 127.0.0.1:8765| API[FastAPI service]
    API --> Planner[Task planner / Gemini provider]
    API --> Executor[Action executor]
    Executor --> Browser[Playwright browser automation]
    Executor --> DesktopActions[Windows desktop automation]
    API --> SQLite[(SQLite persistence)]
    Browser --> External[Browser apps and websites]
    DesktopActions --> Windows[Windows apps and files]
```

## Main parts

| Area | Location | Responsibility |
| --- | --- | --- |
| Electron main process | `electron/` | Creates application windows, exposes a limited preload bridge, and manages the Python subprocess. |
| Renderer | `src/` | React interface, chat, task progress/history, settings, and WebSocket client state. |
| Backend API | `backend/main.py` | FastAPI lifecycle, WebSocket communication, task coordination, and persistence calls. |
| Planning and execution | `backend/planner/`, `backend/executor/` | Turns user requests into steps and dispatches execution. |
| Automation workflows | `backend/automation/` | Browser, desktop, forms, mail merge, certificates, and invoice workflows. |
| Persistence | `backend/db/` | SQLite schema and database operations. |
| Sample workflows | `demo/`, `docs/GUIDED_WORKFLOWS.md` | Synthetic fixtures and instructions for demonstrating supported workflows. |

## Task lifecycle

1. The user submits a request in the desktop chat.
2. The renderer sends it to the backend over the local WebSocket.
3. The backend plans the task and streams status and step updates back to the renderer.
4. The executor runs the selected actions through the relevant automation module.
5. Task messages and activity are stored in SQLite and shown in the interface.
6. Workflows with external side effects provide a review and approval step before proceeding.

## Local data and configuration

During development, `backend/config.py` places app data in the repository root. In a packaged Windows app, it uses the user's roaming application data directory under `GhostDesk`. The backend initializes its SQLite database at startup. The Electron process currently starts Python by looking up `python` on `PATH`; activate the project's Python environment before running `npm run dev`.

The app uses Gemini for planning and needs a user-provided API key. Keep credentials and machine-specific browser state out of source control. Browser and desktop automation may operate on real accounts, files, and applications, so test with the included synthetic fixtures and review side effects before approving actions.

## Communication boundary

The renderer and backend communicate on `127.0.0.1:8765`. Electron's renderer has Node integration disabled and uses a preload bridge for native operations. Keep new native capabilities behind that bridge rather than exposing Node APIs directly to the renderer.

For supported workflow details and limitations, see the [guided workflow guide](GUIDED_WORKFLOWS.md).
