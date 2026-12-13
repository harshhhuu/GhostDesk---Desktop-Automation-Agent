import sqlite3
import os
import threading
from datetime import datetime
from typing import List, Dict, Any, Optional
from backend.config import DB_PATH, SCHEMA_PATH

# Thread-local storage for connection reuse
_local = threading.local()

def get_connection():
    """Returns a reusable sqlite3 connection for the current thread."""
    if not hasattr(_local, 'conn') or _local.conn is None:
        _local.conn = sqlite3.connect(DB_PATH)
        _local.conn.row_factory = sqlite3.Row
        _local.conn.execute("PRAGMA foreign_keys = ON")
    return _local.conn

def init_db():
    """Initializes the database using the schema.sql script."""
    print(f"Initializing database at: {DB_PATH}")
    if not os.path.exists(SCHEMA_PATH):
        raise FileNotFoundError(f"Schema file not found at: {SCHEMA_PATH}")
        
    with get_connection() as conn:
        with open(SCHEMA_PATH, 'r') as f:
            conn.executescript(f.read())
        # Migration: add conversation_id to messages if it doesn't exist
        try:
            conn.execute("SELECT conversation_id FROM messages LIMIT 1")
        except sqlite3.OperationalError:
            conn.execute("ALTER TABLE messages ADD COLUMN conversation_id TEXT")
            print("Migration: Added conversation_id column to messages table.")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id)")
        conn.commit()
    print("Database initialized successfully.")

# --- Settings Helpers ---

def set_setting(key: str, value: str) -> None:
    """Inserts or updates a setting in the database."""
    with get_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            (key, value)
        )
        conn.commit()

def get_setting(key: str, default: Optional[str] = None) -> Optional[str]:
    """Retrieves a setting value, returning default if not found."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cur.fetchone()
        return row['value'] if row else default

# --- User Helpers ---

def upsert_user(uid: str, email: str, display_name: str = "", photo_url: str = "") -> Dict[str, Any]:
    """Creates or updates a user in the database."""
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO users (id, email, display_name, photo_url, last_login_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET
               email = excluded.email,
               display_name = excluded.display_name,
               photo_url = excluded.photo_url,
               last_login_at = excluded.last_login_at""",
            (uid, email, display_name, photo_url, datetime.now().isoformat())
        )
        conn.commit()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE id = ?", (uid,))
        return dict(cur.fetchone())

def get_user(uid: str) -> Optional[Dict[str, Any]]:
    """Gets a user by ID."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE id = ?", (uid,))
        row = cur.fetchone()
        return dict(row) if row else None

# --- Conversation Helpers ---

def create_conversation(conv_id: str, user_id: str, title: str = "New Chat") -> Dict[str, Any]:
    """Creates a new conversation, ensuring the user exists to satisfy foreign key constraint."""
    now = datetime.now().isoformat()
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id FROM users WHERE id = ?", (user_id,))
        if not cur.fetchone():
            cur.execute(
                "INSERT OR IGNORE INTO users (id, email, display_name, created_at, last_login_at) VALUES (?, ?, ?, ?, ?)",
                (user_id, f"{user_id}@ghostdesk.local" if "@" not in user_id else user_id, user_id, now, now)
            )
        cur.execute(
            "INSERT OR IGNORE INTO conversations (id, user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (conv_id, user_id, title, now, now)
        )
        row = cur.execute("SELECT * FROM conversations WHERE id = ? AND user_id = ?", (conv_id, user_id)).fetchone()
        if row is None:
            raise ValueError("Conversation ID belongs to another user.")
        return dict(row)

def get_conversations(user_id: str) -> List[Dict[str, Any]]:
    """Gets all conversations for a user, ordered by most recent."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM conversations WHERE user_id = ? ORDER BY updated_at DESC",
            (user_id,)
        )
        return [dict(row) for row in cur.fetchall()]

def get_conversation(conv_id: str) -> Optional[Dict[str, Any]]:
    """Gets a single conversation by ID."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM conversations WHERE id = ?", (conv_id,))
        row = cur.fetchone()
        return dict(row) if row else None

def update_conversation(conv_id: str, title: Optional[str] = None) -> None:
    """Updates a conversation's title and updated_at timestamp."""
    with get_connection() as conn:
        if title is not None:
            conn.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                (title, datetime.now().isoformat(), conv_id)
            )
        else:
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (datetime.now().isoformat(), conv_id)
            )
        conn.commit()

def delete_conversation(conv_id: str) -> None:
    """Deletes a conversation and its messages."""
    with get_connection() as conn:
        conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conv_id,))
        conn.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))
        conn.commit()

def get_messages_by_conversation(conv_id: str) -> List[Dict[str, Any]]:
    """Gets all messages for a specific conversation."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
            (conv_id,)
        )
        return [dict(row) for row in cur.fetchall()]

def recent_planner_history(conv_id: str, message_id: str) -> List[Dict[str, str]]:
    """Read compact context preceding this request, scoped to its conversation."""
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT role, substr(content, 1, 301) AS content FROM messages
               WHERE conversation_id = ? AND rowid < (
                   SELECT rowid FROM messages WHERE id = ? AND conversation_id = ?
               ) ORDER BY rowid DESC LIMIT 8""",
            (conv_id, message_id, conv_id),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


# --- Message Helpers ---

def save_message(msg_id: str, role: str, content: str, task_id: Optional[str] = None, conversation_id: Optional[str] = None, user_id: str = "guest") -> None:
    """Saves a chat message into the database, safely handling foreign key constraints."""
    with get_connection() as conn:
        cur = conn.cursor()
        now = datetime.now().isoformat()
        
        # Ensure conversation exists if ID is provided
        if conversation_id:
            cur.execute("SELECT id FROM conversations WHERE id = ?", (conversation_id,))
            if not cur.fetchone():
                # Ensure user exists for foreign key
                cur.execute("SELECT id FROM users WHERE id = ?", (user_id,))
                if not cur.fetchone():
                    cur.execute(
                        "INSERT OR IGNORE INTO users (id, email, display_name, created_at, last_login_at) VALUES (?, ?, ?, ?, ?)",
                        (user_id, "user@example.com", "User", now, now)
                    )
                cur.execute(
                    "INSERT OR IGNORE INTO conversations (id, user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (conversation_id, user_id, "New Chat", now, now)
                )

        try:
            cur.execute(
                "INSERT INTO messages (id, role, content, task_id, conversation_id, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (msg_id, role, content, task_id, conversation_id, now)
            )
            conn.commit()
        except sqlite3.IntegrityError:
            # Fallback without conversation_id if FK fails
            cur.execute(
                "INSERT INTO messages (id, role, content, task_id, conversation_id, created_at) VALUES (?, ?, ?, ?, NULL, ?)",
                (msg_id, role, content, task_id, now)
            )
            conn.commit()

    if conversation_id:
        try:
            update_conversation(conversation_id)
        except Exception:
            pass

def get_messages() -> List[Dict[str, Any]]:
    """Loads all chat messages sorted by created_at."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM messages ORDER BY created_at ASC")
        rows = cur.fetchall()
        return [dict(row) for row in rows]

# --- Action Log Helpers ---

def log_action(task_id: Optional[str], level: str, message: str) -> int:
    """Inserts an entry into the action log and returns its ID."""
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO action_log (task_id, level, message, timestamp) VALUES (?, ?, ?, ?)",
            (task_id, level, message, datetime.now().isoformat())
        )
        conn.commit()
        return cur.lastrowid or 0

# --- Task & Steps Helpers (Skeleton for Phase 2/3) ---

def create_task(task_id: str, command: str) -> None:
    """Creates a new task in the tasks table."""
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO tasks (id, command, status, started_at) VALUES (?, ?, 'planning', ?)",
            (task_id, command, datetime.now().isoformat())
        )
        conn.commit()

def update_task_status(task_id: str, status: str, result: Optional[str] = None, error: Optional[str] = None) -> None:
    """Updates the status and results/errors for a task."""
    completed_at = datetime.now().isoformat() if status in ('completed', 'failed', 'cancelled', 'partial', 'needs_confirmation') else None
    with get_connection() as conn:
        conn.execute(
            "UPDATE tasks SET status = ?, result = ?, error = ?, completed_at = ? WHERE id = ?",
            (status, result, error, completed_at, task_id)
        )
        conn.commit()

def get_tasks(limit: int = 100) -> List[Dict[str, Any]]:
    """Return recent task records for the Task History view."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, command, status, steps_total, steps_completed, result, error, started_at, completed_at "
            "FROM tasks ORDER BY started_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in rows]
