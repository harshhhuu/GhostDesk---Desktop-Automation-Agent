import asyncio
import json
import uuid
import sys
import os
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
from backend.db.database import (
    init_db,
    set_setting,
    get_setting,
    save_message,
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

app = FastAPI(title="GhostDesk AI Backend")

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
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                print(f"Error broadcasting message: {e}")
                self.active_connections.remove(connection)

manager = ConnectionManager()

# --- Message Envelope Wrapper ---
def create_envelope(msg_type: str, payload: Any) -> Dict[str, Any]:
    return {
        "type": msg_type,
        "id": str(uuid.uuid4()),
        "timestamp": datetime.now().isoformat(),
        "payload": payload
    }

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
        # 2. Initialize LLM provider
        from backend.llm.provider import get_provider
        from backend.planner.task_planner import TaskPlanner
        from backend.automation.browser import BrowserAutomation
        from backend.executor.action_executor import ActionExecutor

        provider = get_provider()
        planner = TaskPlanner(provider)

        # 3. Plan + Launch browser IN PARALLEL (speed rule #5)
        log_action(task_id, "info", f"Planning task: '{command}'")
        browser = get_active_browser()

        plan_task = asyncio.create_task(planner.plan(command))
        browser_task = asyncio.create_task(browser.launch())

        plan = await plan_task
        await browser_task

        log_action(task_id, "success", f"Plan generated: {len(plan.steps)} steps")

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
            "summary": reply_content,
        }))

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
                asyncio.create_task(run_task(command, websocket))
                
            elif msg_type == "settings:update":
                api_key = payload.get("apiKey", "")
                set_setting("gemini_api_key", api_key)
                await manager.send_json(
                    create_envelope("status", {"state": "idle", "message": "Settings updated"}),
                    websocket
                )
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(websocket)

@app.on_event("startup")
def on_startup():
    # Setup database folder and schema tables
    init_db()

@app.on_event("shutdown")
async def on_shutdown():
    global _active_browser
    if _active_browser:
        await _active_browser.close()

if __name__ == "__main__":
    uvicorn.run("backend.main:app", host=WS_HOST, port=WS_PORT, reload=False)
