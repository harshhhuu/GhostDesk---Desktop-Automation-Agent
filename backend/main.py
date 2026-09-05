import asyncio
import json
import uuid
import sys
import os
from contextlib import asynccontextmanager
from datetime import datetime
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any

# Ensure the parent directory is on sys.path so imports resolve
# regardless of how the script is invoked (e.g. `python backend/main.py`)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.config import WS_HOST, WS_PORT
from backend.utils import create_envelope
from backend.db.database import (
    init_db,
    set_setting,
    get_setting,
    save_message,
    get_messages,
    log_action,
    create_task,
    update_task_status
)

# Global active browser instance so browser persists across tasks
_active_browser = None

def get_active_browser():
    global _active_browser
    if _active_browser is None:
        from backend.automation.browser import BrowserAutomation
        _active_browser = BrowserAutomation()
    return _active_browser

# --- Lifespan (replaces deprecated on_event) ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_db()
    yield
    # Shutdown
    global _active_browser
    if _active_browser:
        await _active_browser.close()

app = FastAPI(title="GhostDesk AI Backend", lifespan=lifespan)

# Enable CORS for frontend development server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- REST Models ---
class SettingsPayload(BaseModel):
    apiKey: str

class AllSettingsPayload(BaseModel):
    apiKey: str = ""
    model: str = ""
    confirm_delete: str = "true"
    no_auto_password: str = "true"
    ask_before_email: str = "true"

# --- REST Endpoints ---
@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.get("/api/settings")
def load_settings():
    api_key = get_setting("gemini_api_key", "")
    return {"apiKey": api_key}

@app.post("/api/settings")
def save_settings(payload: SettingsPayload):
    set_setting("gemini_api_key", payload.apiKey)
    return {"status": "success"}

@app.get("/api/settings/all")
def load_all_settings():
    return {
        "apiKey": get_setting("gemini_api_key", ""),
        "model": get_setting("model", "gemini-3.6-flash"),
        "confirm_delete": get_setting("confirm_delete", "true"),
        "no_auto_password": get_setting("no_auto_password", "true"),
        "ask_before_email": get_setting("ask_before_email", "true"),
    }

@app.post("/api/settings/all")
def save_all_settings(payload: AllSettingsPayload):
    if payload.apiKey:
        set_setting("gemini_api_key", payload.apiKey)
    if payload.model:
        set_setting("model", payload.model)
    set_setting("confirm_delete", payload.confirm_delete)
    set_setting("no_auto_password", payload.no_auto_password)
    set_setting("ask_before_email", payload.ask_before_email)
    return {"status": "success"}

@app.get("/api/screen/live")
async def get_live_screen():
    """Return a live screenshot and foreground app info for the LiveView tab."""
    from backend.context.screen_context import ScreenContext
    ctx = ScreenContext()
    context = await ctx.get_context(include_screenshot=True)
    return {
        "foreground_app": context.get("friendly_name", "Desktop"),
        "window_title": context.get("window_title", ""),
        "screenshot_b64": context.get("screenshot_b64", ""),
    }

# --- WebSocket Manager ---
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"WebSocket client connected. Active: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            print(f"WebSocket client disconnected. Active: {len(self.active_connections)}")

    async def send_json(self, message: Dict[str, Any], websocket: WebSocket):
        await websocket.send_json(message)

    async def broadcast(self, message: Dict[str, Any]):
        dead_connections = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                print(f"Error broadcasting message: {e}")
                dead_connections.append(connection)
        # Remove dead connections AFTER iteration to avoid RuntimeError
        for conn in dead_connections:
            if conn in self.active_connections:
                self.active_connections.remove(conn)

manager = ConnectionManager()

# create_envelope is imported from backend.utils

# Track active asyncio tasks for cancellation support
_active_tasks: Dict[str, asyncio.Task] = {}

# --- Real Task Execution Pipeline ---

async def run_task(command: str, websocket: WebSocket):
    """Full AI pipeline: Plan → Launch Browser → Execute → Verify → Report."""
    task_id = f"task-{uuid.uuid4().hex[:8]}"
    create_task(task_id, command)

    # Helper to send messages to this specific client
    async def send(msg):
        await manager.send_json(msg, websocket)

    # 1. Notify frontend — task started
    await send(create_envelope("task:start", {
        "taskId": task_id,
        "command": command,
    }))

    try:
        # 2. Initialize LLM provider & load recent conversation context
        from backend.llm.provider import get_provider
        from backend.planner.task_planner import TaskPlanner
        from backend.automation.browser import BrowserAutomation
        from backend.executor.action_executor import ActionExecutor
        from backend.context.screen_context import ScreenContext

        # Fetch recent chat context for conversational memory
        history_rows = get_messages()
        # Exclude the newly saved user message to get previous history
        history = [
            {"role": row["role"], "content": row["content"]}
            for row in history_rows[:-1]
        ][-8:]

        # Capture live desktop context (what app is the user in right now?)
        screen_ctx = ScreenContext()
        screen_context = await screen_ctx.get_context(include_screenshot=False)
        active_app = screen_context.get("friendly_name", "Desktop")
        window_title = screen_context.get("window_title", "")

        provider = get_provider()
        planner = TaskPlanner(provider)

        # Notify frontend: Thinking stage 1 (Context + app detection)
        await send(create_envelope("task:thinking", {
            "taskId": task_id,
            "stage": "analyzing",
            "text": f"Detected active app: {active_app} — Reviewing command & memory...",
        }))

        # 3. Plan + Launch browser IN PARALLEL (speed rule #5)
        log_action(task_id, "info", f"Planning task: '{command}' (active app: {active_app} — {window_title})")
        browser = get_active_browser()

        # Notify frontend: Thinking stage 2 (Planning across tools)
        await send(create_envelope("task:thinking", {
            "taskId": task_id,
            "stage": "planning",
            "text": "Synthesizing execution plan across 38 tools...",
        }))

        plan_task = asyncio.create_task(planner.plan(command, history=history, screen_context=screen_context))
        browser_task = asyncio.create_task(browser.launch())

        plan = await plan_task
        await browser_task

        log_action(task_id, "success", f"Plan generated: {len(plan.steps)} steps (reasoning: {plan.reasoning})")

        # Notify frontend: Thinking stage 3 (Plan ready with reasoning)
        await send(create_envelope("task:thinking", {
            "taskId": task_id,
            "stage": "ready",
            "reasoning": plan.reasoning,
            "text": f"Plan formulated with {len(plan.steps)} steps.",
        }))

        # 4. Send plan to frontend
        plan_steps = [
            {
                "step": s.step,
                "tool": s.tool,
                "description": s.description,
                "status": "pending",
            }
            for s in plan.steps
        ]
        await send(create_envelope("task:plan", {
            "taskId": task_id,
            "reasoning": plan.reasoning,
            "steps": plan_steps,
        }))

        # 5. Execute the plan
        executor = ActionExecutor(
            browser=browser,
            provider=provider,
            send=send,
            task_id=task_id,
        )
        summary = await executor.execute(plan)

        # Keep browser open after task completes so the user can see & inspect the final page!

        # 6. Complete task
        update_task_status(task_id, "completed", result=summary)
        reply_content = f"I've completed your task: **\"{command}\"**!\n\n{summary}"
        save_message(str(uuid.uuid4()), "assistant", reply_content, task_id)

        await send(create_envelope("task:complete", {
            "taskId": task_id,
            "reasoning": plan.reasoning,
            "summary": reply_content,
        }))

    except asyncio.CancelledError:
        log_action(task_id, "warning", "Task cancelled by user")
        update_task_status(task_id, "cancelled", result="Task stopped by user.")
        save_message(str(uuid.uuid4()), "assistant", "⏹️ **Task stopped.** Execution was cancelled by user.", task_id)
        await send(create_envelope("task:complete", {
            "taskId": task_id,
            "summary": "⏹️ **Task stopped.** Execution was cancelled by user.",
        }))
        raise

    except ValueError as e:
        # No API key configured — run mock instead
        error_msg = str(e)
        log_action(task_id, "error", f"LLM error: {error_msg}")
        update_task_status(task_id, "failed", error=error_msg)

        await send(create_envelope("task:complete", {
            "taskId": task_id,
            "summary": f"⚠️ {error_msg}\n\nPlease set your Gemini API key in Settings.",
        }))

    except Exception as e:
        # Unexpected error
        error_msg = f"Task execution failed: {e}"
        log_action(task_id, "error", error_msg)
        update_task_status(task_id, "failed", error=str(e))

        await send(create_envelope("task:complete", {
            "taskId": task_id,
            "summary": f"❌ {error_msg}",
        }))

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            msg_type = message.get("type")
            payload = message.get("payload", {})
            
            print(f"Received message of type: {msg_type}")
            
            if msg_type == "task:start":
                command = payload.get("command", "")
                save_message(message.get("id", str(uuid.uuid4())), "user", command)
                # Run the task execution loop as background task
                task_async = asyncio.create_task(run_task(command, websocket))
                # Track for cancellation
                task_id_ref = f"latest-{id(websocket)}"
                _active_tasks[task_id_ref] = task_async
                task_async.add_done_callback(lambda _: _active_tasks.pop(task_id_ref, None))

            elif msg_type == "task:cancel":
                task_id_ref = f"latest-{id(websocket)}"
                task_async = _active_tasks.get(task_id_ref)
                if task_async and not task_async.done():
                    task_async.cancel()
                    await manager.send_json(
                        create_envelope("task:complete", {
                            "taskId": payload.get("taskId", ""),
                            "summary": "⚠️ Task was cancelled by user.",
                        }),
                        websocket
                    )
                
            elif msg_type == "settings:update":
                api_key = payload.get("apiKey", "")
                if api_key:
                    set_setting("gemini_api_key", api_key)
                if payload.get("model"):
                    set_setting("model", payload["model"])
                for key in ["confirm_delete", "no_auto_password", "ask_before_email"]:
                    if key in payload:
                        set_setting(key, payload[key])
                await manager.send_json(
                    create_envelope("status", {"state": "idle", "message": "Settings updated"}),
                    websocket
                )
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(websocket)

# Startup/shutdown handled by lifespan context manager above

if __name__ == "__main__":
    uvicorn.run("backend.main:app", host=WS_HOST, port=WS_PORT, reload=False)
