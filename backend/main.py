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

# --- Mock Executor Loop (Week 2 Mocking) ---
async def run_mock_task(command: str, websocket: WebSocket):
    task_id = f"task-{uuid.uuid4().hex[:8]}"
    create_task(task_id, command)
    
    # 1. Broadcast task start
    await manager.send_json(
        create_envelope("task:start", {
            "taskId": task_id,
            "command": command
        }),
        websocket
    )
    
    # 2. Simulate Planning
    log_action(task_id, "info", f"Received command: '{command}'")
    await asyncio.sleep(1)
    
    steps = [
        {"step": 1, "tool": "browser_navigate", "description": "Open website"},
        {"step": 2, "tool": "browser_type", "description": "Search for query"},
        {"step": 3, "tool": "browser_click", "description": "Select item"},
    ]
    
    await manager.send_json(
        create_envelope("task:plan", {
            "taskId": task_id,
            "steps": steps
        }),
        websocket
    )
    
    # 3. Simulate step execution
    for i, step in enumerate(steps, 1):
        # Step start
        log_action(task_id, "action", f"Executing: {step['description']}")
        await manager.send_json(
            create_envelope("task:step:start", {
                "taskId": task_id,
                "stepIndex": i,
                "description": step["description"]
            }),
            websocket
        )
        
        await asyncio.sleep(1.5)
        
        # Step complete
        log_action(task_id, "success", f"Completed: {step['description']}")
        await manager.send_json(
            create_envelope("task:step:done", {
                "taskId": task_id,
                "stepIndex": i,
                "result": f"Executed tool {step['tool']} successfully.",
                "verified": True
            }),
            websocket
        )
    
    # 4. Complete task
    update_task_status(task_id, "completed", result="Task completed successfully (mocked).")
    
    reply_content = f"I've completed your task: **\"{command}\"**!\n\nAll 3 execution steps were simulated successfully."
    save_message(str(uuid.uuid4()), "assistant", reply_content, task_id)
    
    await manager.send_json(
        create_envelope("task:complete", {
            "taskId": task_id,
            "summary": reply_content
        }),
        websocket
    )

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
                asyncio.create_task(run_mock_task(command, websocket))
                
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

if __name__ == "__main__":
    uvicorn.run("backend.main:app", host=WS_HOST, port=WS_PORT, reload=False)
