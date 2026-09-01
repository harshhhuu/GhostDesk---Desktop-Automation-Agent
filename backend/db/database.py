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
    return _local.conn

def init_db():
    """Initializes the database using the schema.sql script."""
    print(f"Initializing database at: {DB_PATH}")
    if not os.path.exists(SCHEMA_PATH):
        raise FileNotFoundError(f"Schema file not found at: {SCHEMA_PATH}")
        
    with get_connection() as conn:
        with open(SCHEMA_PATH, 'r') as f:
            conn.executescript(f.read())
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

# --- Message Helpers ---

def save_message(msg_id: str, role: str, content: str, task_id: Optional[str] = None) -> None:
    """Saves a chat message into the database."""
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO messages (id, role, content, task_id, created_at) VALUES (?, ?, ?, ?, ?)",
            (msg_id, role, content, task_id, datetime.now().isoformat())
        )
        conn.commit()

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
    completed_at = datetime.now().isoformat() if status in ('completed', 'failed', 'cancelled') else None
    with get_connection() as conn:
        conn.execute(
            "UPDATE tasks SET status = ?, result = ?, error = ?, completed_at = ? WHERE id = ?",
            (status, result, error, completed_at, task_id)
        )
        conn.commit()
