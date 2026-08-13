# 👻 GhostDesk — Team Collaboration Plan

## Team Structure

| Role | Person | Responsibilities |
|------|--------|-----------------|
| **Member 1** | Harsh (@harshhhuu) | Architecture decisions, code review, merge approvals, Planner + Executor modules |
| **Member 2** | TBD | Frontend UI (React components, CSS, animations) |
| **Member 3** | TBD | Python backend (FastAPI, WebSocket, database) |
| **Member 4** | TBD | Automation modules (Playwright, system automation, screen capture) |

---

## Git Branching Strategy

```
main          ──●──────────────────●──────────────────●──── (production-ready, protected)
                ↑                   ↑                   ↑
                │ merge PR          │ merge PR          │
                │ (lead approves)   │                   │
test          ──●────●────●────●───●────●────●────●───●── (integration branch)
                     ↑    ↑    ↑        ↑    ↑    ↑
                     │    │    │        │    │    │
feature/*     ──●──●─┘    │    │   ──●──┘    │    │       (each member works here)
                          │    │             │    │
feature/*            ──●──┘    │        ──●──┘    │
                               │                  │
feature/*                 ──●──┘             ──●──┘
```

### Branch Rules

| Branch | Who Can Push | Who Merges | Protection |
|--------|-------------|------------|------------|
| `main` | Nobody directly | **Only lead** (via PR from `test`) | ✅ Protected |
| `test` | Nobody directly | **Only lead** (via PR from `feature/*`) | ✅ Protected |
| `feature/*` | The assigned member | Author creates PR → `test` | ❌ Not protected |

### Branch Naming Convention

```
feature/frontend-chat-ui          ← Member 2
feature/frontend-liveview         ← Member 2
feature/backend-websocket         ← Member 3
feature/backend-database          ← Member 3
feature/automation-playwright     ← Member 4
feature/automation-screen-capture ← Member 4
feature/planner-gemini            ← Lead
feature/executor-react-loop       ← Lead
fix/sidebar-animation             ← Anyone (bug fixes)
docs/architecture-readme          ← Anyone
```

---

## Work Distribution by Phase

### Phase 1 — Foundation (Weeks 1-2) ✅ Done

| Task | Assigned To | Status |
|------|------------|--------|
| Electron + React shell | Lead | ✅ |
| Python FastAPI + WebSocket server | Lead | ✅ |
| SQLite database setup + schema | Lead | ✅ |
| Electron ↔ Python bridge | Lead | ✅ |
| Frontend WebSocket integration | Lead | ✅ |

### Phase 2 — Browser Agent (Weeks 3-5)

| Task | Assigned To | Branch |
|------|------------|--------|
| Playwright BrowserAutomation class | Member 4 | `feature/automation-playwright` |
| Gemini integration + TaskPlanner | Lead | `feature/planner-gemini` |
| ActionExecutor + verify loop | Lead | `feature/executor-core` |
| Task History UI + step timeline | Member 2 | `feature/frontend-task-history` |
| API endpoint wiring (REST + WS routes) | Member 3 | `feature/backend-api-routes` |
| Polish Chat UI (markdown, code blocks) | Member 2 | `feature/frontend-chat-polish` |

### Phase 3 — Vision + Desktop (Weeks 6-9)

| Task | Assigned To | Branch |
|------|------------|--------|
| Screen Mind (Gemini Vision) | Lead | `feature/vision-screen-mind` |
| Set-of-Mark overlay | Member 4 | `feature/automation-set-of-mark` |
| Virtual Desktop Manager | Member 4 | `feature/automation-virtual-desktop` |
| System automation (files, apps) | Member 4 | `feature/automation-system` |
| Tools Manager UI | Member 2 | `feature/frontend-tools-manager` |
| Memory Manager (SQLite) | Member 3 | `feature/backend-memory` |
| Live View component | Member 2 | `feature/frontend-liveview` |

### Phase 4-5 — Intelligence + Polish (Weeks 10-16)

| Task | Assigned To | Branch |
|------|------------|--------|
| MCP client integration | Member 3 | `feature/backend-mcp` |
| Error recovery + re-planning | Lead | `feature/planner-recovery` |
| Settings persistence | Member 2 | `feature/frontend-settings` |
| System tray + hotkeys | Member 3 | `feature/backend-tray` |
| Packaging (electron-builder) | Lead | `feature/packaging` |
| Testing + documentation | Everyone | `feature/testing-*` |

---

## PR Workflow

```
1. Pick a task from the tables above
2. Create branch:  git checkout -b feature/my-task-name
3. Work on it, commit locally
4. Push:           git push origin feature/my-task-name
5. Create PR on GitHub:  feature/my-task-name → test
6. PR template auto-fills
7. GitHub Actions runs TS check + build
8. Lead reviews the PR (approve / request changes)
9. Lead merges the PR into test
10. Periodically, lead merges test → main (release)
```

> **Important:** Only the lead merges into `test` and `main`. Members create PRs — they cannot merge themselves.

---

## Setup for New Team Members

```bash
# Clone the repo
git clone https://github.com/harshhhuu/GhostDesk---Desktop-Automation-Agent.git
cd GhostDesk---Desktop-Automation-Agent

# Install frontend dependencies
npm install

# Install Python backend dependencies
cd backend
pip install -r requirements.txt
cd ..

# Start development
npm run dev
```

### Daily Workflow

```bash
# Start work — always pull latest from test first
git checkout test
git pull origin test
git checkout -b feature/my-task-name

# Work, commit, push
git add .
git commit -m "feat: add browser automation class"
git push origin feature/my-task-name
# Then create PR on GitHub

# Stay updated with test
git checkout test
git pull origin test
git checkout feature/my-task-name
git merge test  # resolve conflicts if any
```
