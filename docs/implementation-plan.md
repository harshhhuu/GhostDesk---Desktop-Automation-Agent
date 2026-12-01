# GhostDesk — Feature Implementation Plan

## Overview
Four major features to implement across frontend (React/Electron) and backend (Python/FastAPI).

---

## Feature 1: 🔐 Firebase Authentication (Google Sign-In)

> [!NOTE]
> Firebase Auth free tier supports **50K MAU** — perfect for a capstone project. Google Sign-In provides the smoothest UX.

### Architecture
```mermaid
sequenceDiagram
    participant User
    participant Electron
    participant Firebase
    participant Backend

    User->>Electron: Click "Sign in with Google"
    Electron->>Firebase: signInWithPopup(GoogleAuthProvider)
    Firebase-->>Electron: UserCredential (uid, email, displayName, photoURL)
    Electron->>Backend: POST /api/auth/login {uid, email, displayName}
    Backend->>Backend: Upsert user in SQLite `users` table
    Backend-->>Electron: {user_id, token}
    Electron->>Electron: Store auth state in Zustand + localStorage
```

### What We Build
- **Firebase project setup** — config file with API keys
- **Auth screen** — Login page with Google Sign-In button (shown when not authenticated)
- **Backend user table** — `users` table in SQLite
- **Auth middleware** — user_id passed with all WebSocket/REST requests
- **Profile display** — User avatar + name in sidebar

---

## Feature 2: 💬 Chat History (Persistent Conversations)

> [!IMPORTANT]
> Every AI chat app has this — conversation threads that persist across sessions, with the ability to create new chats and switch between old ones.

### Architecture
```mermaid
erDiagram
    users ||--o{ conversations : has
    conversations ||--o{ messages : contains
    conversations ||--o{ tasks : contains

    users {
        text id PK
        text email
        text display_name
        text photo_url
        text created_at
    }
    conversations {
        text id PK
        text user_id FK
        text title
        text created_at
        text updated_at
    }
    messages {
        integer id PK
        text conversation_id FK
        text role
        text content
        text task_id
        text created_at
    }
```

### What We Build
- **`conversations` table** — Groups messages into threads
- **Sidebar conversation list** — Scrollable list of past chats with titles
- **Auto-title** — First user message becomes the conversation title (or LLM-generated)
- **New Chat button** — Creates a fresh conversation
- **Conversation switching** — Click to load old messages
- **Delete conversation** — Swipe or button to remove
- **Backend APIs** — CRUD for conversations, load messages by conversation_id
- **WebSocket updates** — Include conversation_id in all task messages

---

## Feature 3: 🏝️ Dynamic Island / Notch Display

> [!TIP]
> Inspired by Apple's Dynamic Island — a persistent notch at the top center of the app that expands into a mini live view when a task is running.

### States
```mermaid
stateDiagram-v2
    [*] --> Idle: App starts
    Idle --> Listening: Task initiated
    Listening --> Expanded: Animation (300ms)
    Expanded --> Expanded: Live updates (steps, screenshots)
    Expanded --> Compact: User clicks collapse
    Compact --> Expanded: User clicks expand
    Expanded --> Idle: Task completes (fade out)
    Compact --> Idle: Task completes
```

### What We Build
- **Notch component** — Fixed pill at top-center of window (always visible as a subtle bar)
- **Idle state** — Thin dark pill, shows GhostDesk logo or status dot
- **Active/Compact state** — Pill expands slightly, shows step count + mini progress
- **Expanded state** — Pill expands into a small floating card (~300×200px) with:
  - Live screenshot thumbnail
  - Current step description
  - Progress indicator
  - Collapse button
- **CSS animations** — Smooth spring-like transitions between states
- **Replaces LiveView** — The notch IS the live view now, no separate page needed

---

## Feature 4: 🎫 Ticket Booking (Start with Bus — RedBus)

> [!NOTE]
> Starting with **bus booking via RedBus** as it's the most accessible (no mandatory login for search, straightforward UI). This demonstrates GhostDesk's automation capabilities on a real-world task.

### What We Build
- **Enhanced planner prompt** — Add specific instructions for RedBus booking flow
- **Booking-specific tools** — Form filling, date picker interaction, seat selection
- **Booking confirmation UI** — Show booking details in chat before confirming
- **Safety gate** — Always ask user confirmation before payment step

---

## Implementation Order

| Phase | Feature | Effort |
|-------|---------|--------|
| **Phase 1** | Firebase Auth + User table | ~1 hour |
| **Phase 2** | Chat History (conversations) | ~1.5 hours |
| **Phase 3** | Notch / Dynamic Island | ~1 hour |
| **Phase 4** | Bus Booking (RedBus) | ~1 hour |

---

## Ready to proceed?

