-- Settings Table
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Tasks Table
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    command TEXT NOT NULL,
    plan TEXT,                    -- JSON
    status TEXT DEFAULT 'planning',  -- planning, running, completed, failed, cancelled
    steps_total INTEGER DEFAULT 0,
    steps_completed INTEGER DEFAULT 0,
    result TEXT,
    error TEXT,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

-- Steps within tasks
CREATE TABLE IF NOT EXISTS task_steps (
    id TEXT PRIMARY KEY,
    task_id TEXT REFERENCES tasks(id) ON DELETE CASCADE,
    step_number INTEGER NOT NULL,
    tool TEXT NOT NULL,
    args TEXT,                    -- JSON
    description TEXT,
    status TEXT DEFAULT 'pending', -- pending, running, completed, failed
    result TEXT,
    screenshot_path TEXT,
    started_at TIMESTAMP,
    completed_at TIMESTAMP
);

-- Chat messages
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    role TEXT NOT NULL,           -- user, assistant, system
    content TEXT NOT NULL,
    task_id TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Action log
CREATE TABLE IF NOT EXISTS action_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT,
    level TEXT DEFAULT 'info',    -- info, action, error, success
    message TEXT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Memory Table (For Phase 4)
CREATE TABLE IF NOT EXISTS memory (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,           -- task_pattern, ui_pattern, preference
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    source_task_id TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_steps_task ON task_steps(task_id);
CREATE INDEX IF NOT EXISTS idx_messages_time ON messages(created_at);
CREATE INDEX IF NOT EXISTS idx_log_task ON action_log(task_id);
