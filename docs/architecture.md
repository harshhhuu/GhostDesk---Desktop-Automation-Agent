# GhostDesk — Architecture & Implementation Plan

This document covers the full architecture and implementation history of GhostDesk.

## Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Desktop Shell** | Electron + electron-vite | Frameless window, system tray, global hotkeys |
| **Frontend** | React 19 + TypeScript + Zustand | UI components, state management, WebSocket client |
| **Backend** | Python + FastAPI + WebSocket | AI orchestration, task execution, database |
| **Database** | SQLite | Settings, task history, chat messages, action logs |
| **AI** | Google Gemini API | Planning, vision analysis, natural language understanding |
| **Automation** | Playwright + pyautogui + uiautomation | Browser & desktop automation on virtual desktop |

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                    Electron Shell                     │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ main.ts  │  │ preload.ts   │  │ python-      │  │
│  │ (window  │  │ (contextBridge│  │ bridge.ts    │  │
│  │  + IPC)  │  │  + IPC)      │  │ (subprocess) │  │
│  └──────────┘  └──────────────┘  └──────┬───────┘  │
│                                          │ spawns    │
│  ┌──────────────────────────────┐        │          │
│  │     React Renderer (src/)    │        │          │
│  │  ┌────────┐ ┌────────────┐  │        │          │
│  │  │Zustand │ │ useWebSocket│──┼────┐   │          │
│  │  │ Store  │ │   Hook     │  │    │   │          │
│  │  └────────┘ └────────────┘  │    │   │          │
│  │  ┌────────────────────────┐ │    │   │          │
│  │  │ Components:            │ │    │   │          │
│  │  │ Chat, LiveView, Tasks, │ │    │   │          │
│  │  │ Tools, Settings, Sidebar│ │    │   │          │
│  │  └────────────────────────┘ │    │   │          │
│  └──────────────────────────────┘    │   │          │
└──────────────────────────────────────┼───┼──────────┘
                                       │   │
                              WebSocket │   │ stdin/stdout
                              :8765     │   │
                                       ▼   ▼
                              ┌─────────────────┐
                              │  Python Backend  │
                              │  (FastAPI)       │
                              │  ┌─────────────┐ │
                              │  │ Task Runner  │ │
                              │  │ (mock/real)  │ │
                              │  └─────────────┘ │
                              │  ┌─────────────┐ │
                              │  │ SQLite DB    │ │
                              │  │ ghostdesk.db │ │
                              │  └─────────────┘ │
                              └─────────────────┘
```

## File Map

```
ghostdesk/
├── .github/
│   ├── CODEOWNERS                    # Auto-assigns lead as PR reviewer
│   ├── pull_request_template.md      # PR checklist for team
│   └── workflows/ci.yml             # GitHub Actions — TS check + build
│
├── backend/                          # Python (FastAPI)
│   ├── __init__.py
│   ├── config.py                     # Paths, ports, model names
│   ├── requirements.txt              # Python deps
│   ├── main.py                       # FastAPI server + WebSocket + mock executor
│   └── db/
│       ├── __init__.py
│       ├── schema.sql                # 5 tables: settings, tasks, steps, messages, memory
│       └── database.py               # SQLite CRUD helpers
│
├── electron/                         # Electron Main Process
│   ├── main.ts                       # Window creation, IPC handlers, hotkey
│   ├── preload.ts                    # contextBridge (electronAPI)
│   └── python-bridge.ts             # Spawns/kills Python subprocess
│
├── src/                              # React Renderer
│   ├── main.tsx                      # ReactDOM entry
│   ├── App.tsx                       # Root: Sidebar + view router + WS init
│   ├── index.html                    # HTML shell (Inter + JetBrains Mono fonts)
│   ├── index.css                     # Global design tokens + animations
│   ├── env.d.ts                      # Vite client types
│   ├── electron.d.ts                 # window.electronAPI type declarations
│   ├── hooks/
│   │   └── useWebSocket.ts           # WS connection, reconnect, state dispatch
│   ├── stores/
│   │   ├── types.ts                  # ViewType, AgentStatus, Task, PlanStep, etc.
│   │   └── appStore.ts              # Zustand store (navigation, chat, tasks, log)
│   └── components/
│       ├── Chat/                     # Chat UI (messages, input, markdown rendering)
│       ├── Sidebar/                  # Navigation + status + mini action log
│       ├── LiveView/                 # Ghost desktop screenshot feed (Phase 3)
│       ├── Tasks/                    # Task history + step replay (Phase 3)
│       ├── Tools/                    # MCP tool server manager (Phase 3)
│       └── Settings/                 # API key, model selection, safety toggles
│
├── docs/                             # Project documentation
├── package.json                      # Electron + React deps (pinned versions)
├── electron.vite.config.ts           # Build config (main / preload / renderer)
├── tsconfig.json                     # Project references root
├── tsconfig.web.json                 # React/renderer TS config
├── tsconfig.node.json                # Electron/main TS config
├── .gitignore
├── CONTRIBUTING.md                   # Team contribution rules
└── README.md
```

## Database Schema

5 tables in `ghostdesk.db`:
- **settings** — key/value store (API keys, preferences)
- **tasks** — task records (command, status, plan JSON, timestamps)
- **task_steps** — individual execution steps within a task
- **messages** — chat message history
- **action_log** — detailed execution log entries
- **memory** — learned patterns for future tasks (Phase 4)

## WebSocket Message Protocol

| Event | Direction | Payload |
|-------|-----------|---------|
| `task:start` | Client → Server | `{ command }` |
| `task:start` | Server → Client | `{ taskId, command }` |
| `task:plan` | Server → Client | `{ taskId, steps[] }` |
| `task:step:start` | Server → Client | `{ taskId, stepIndex, description }` |
| `task:step:done` | Server → Client | `{ taskId, stepIndex, result, verified }` |
| `task:complete` | Server → Client | `{ taskId, summary }` |
| `status` | Server → Client | `{ state }` |

## Phase Roadmap

- **Phase 1 (Weeks 1-2)** ✅ — Electron shell, React UI, Python backend, WebSocket comms
- **Phase 2 (Weeks 3-5)** — Gemini Planner, Browser Automation (Playwright), Action Executor
- **Phase 3 (Weeks 6-9)** — Vision (Screen Mind), Virtual Desktop, System Automation
- **Phase 4 (Weeks 10-12)** — MCP Integration, Memory/Learning, Error Recovery
- **Phase 5 (Weeks 13-16)** — Packaging, Testing, Documentation, Polish
