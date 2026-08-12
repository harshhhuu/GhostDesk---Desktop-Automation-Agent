# Contributing to GhostDesk

## Setup

```bash
git clone https://github.com/YOUR_USERNAME/ghostdesk.git
cd ghostdesk
npm install
npm run dev          # starts Electron app
```

## Branch Rules

- **Never push directly to `main` or `test`**
- Always create a feature branch from `test`:
  ```bash
  git checkout test
  git pull origin test
  git checkout -b feature/your-task-name
  ```
- When done, push and create a PR to `test`
- Only the project lead merges PRs

## Naming Conventions

| Type | Pattern | Example |
|------|---------|---------|
| Feature branch | `feature/module-description` | `feature/frontend-chat-polish` |
| Bug fix branch | `fix/short-description` | `fix/sidebar-overflow` |
| Commit message | `type: short description` | `feat: add live view screenshot feed` |

### Commit Types
- `feat:` — New feature
- `fix:` — Bug fix
- `style:` — CSS/styling changes (no logic change)
- `refactor:` — Code restructuring (no behavior change)
- `docs:` — Documentation only
- `test:` — Adding tests

## Code Style

- **CSS**: Use design system variables (`var(--accent-primary)`), never hardcoded colors
- **React**: Functional components only, use Zustand for state
- **TypeScript**: Strict mode, no `any` types
- **Python**: Type hints on all functions, async/await for I/O

## Module Ownership

Stay in your assigned module. Don't modify files in other modules without discussing first.

```
Member 2 → src/components/**, src/*.css
Member 3 → backend/**
Member 4 → backend/automation/**, backend/desktop/**
Lead      → backend/core/**, electron/**, architecture decisions
```
