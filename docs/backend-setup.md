# GhostDesk Backend Setup Guide

This guide explains how to install, run, and test the GhostDesk Python backend independently of the Electron/React frontend.

The GhostDesk backend is built using:

- Python
- FastAPI
- Uvicorn
- WebSocket
- SQLite

The backend runs locally on port `8765`.

---

## 1. Backend Overview

The GhostDesk backend is responsible for:

- Running the FastAPI server
- Providing HTTP API endpoints
- Managing WebSocket communication with the frontend
- Receiving incoming tasks
- Generating task plans
- Executing task steps
- Sending task progress updates to connected clients
- Maintaining task and message data using SQLite

The backend can be run and tested independently from the Electron/React frontend.

### Backend URLs

| Purpose | URL |
|---|---|
| Backend server | `http://127.0.0.1:8765` |
| Health check | `http://127.0.0.1:8765/health` |
| WebSocket | `ws://127.0.0.1:8765/ws` |

---

## 2. Prerequisites

Before setting up the backend, make sure the following are installed:

- Windows
- Python 3.13 or later
- Git

Node.js and npm are required for the complete GhostDesk application, but they are **not required to run the Python backend independently**.

### Check Python

Open PowerShell and run:

```powershell
python --version
```

Example:

```text
Python 3.13.x
```

### Check Git

```powershell
git --version
```

---

## 3. Clone the Repository

If the GhostDesk repository has not already been cloned, clone it using:

```powershell
git clone <repository-url>
```

Move into the project directory:

```powershell
cd GhostDesk---Desktop-Automation-Agent
```

If the repository is already available locally, simply open PowerShell in the GhostDesk project directory.

---

## 4. Create the Python Virtual Environment

GhostDesk uses a Python virtual environment for its backend dependencies.

From the project root directory, run:

```powershell
python -m venv backend\.venv
```

This creates the virtual environment at:

```text
backend\.venv
```

The virtual environment keeps the project's Python packages isolated from the system Python installation.

---

## 5. Activate the Virtual Environment

On Windows PowerShell, activate the backend virtual environment using:

```powershell
.\backend\.venv\Scripts\Activate.ps1
```

After successful activation, the terminal should display `(.venv)` at the beginning of the prompt.

Example:

```text
(.venv) PS D:\GhostDesk---Desktop-Automation-Agent>
```

### PowerShell Execution Policy Issue

If PowerShell prevents the activation script from running, use:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the environment again:

```powershell
.\backend\.venv\Scripts\Activate.ps1
```

The execution-policy change applies only to the current PowerShell session.

---

## 6. Install Python Dependencies

With the backend virtual environment activated, install the dependencies listed in `backend/requirements.txt`:

```powershell
pip install -r backend\requirements.txt
```

This installs the Python packages required by the GhostDesk backend.

### Verify the Python Environment

Run:

```powershell
where.exe python
```

The backend virtual environment should appear in the result, for example:

```text
D:\GhostDesk---Desktop-Automation-Agent\backend\.venv\Scripts\python.exe
```

You can also verify the Python version:

```powershell
python --version
```

---

## 7. Run the Backend Independently

The Python backend can be started without running the Electron/React frontend.

Make sure the virtual environment is activated and that the current directory is the GhostDesk project root.

Run:

```powershell
python backend\main.py
```

A successful startup should display messages similar to:

```text
INFO:     Started server process
INFO:     Waiting for application startup.
Initializing database at: D:\GhostDesk---Desktop-Automation-Agent\ghostdesk.db
Database initialized successfully.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8765
```

The exact process ID and database path may differ depending on the local environment.

When the following message appears:

```text
Uvicorn running on http://127.0.0.1:8765
```

the backend is running successfully.

Keep this terminal open while performing the backend tests.

### Stop the Backend

To stop the backend server, press:

```text
CTRL + C
```

---

## 8. Verify the Backend Health

After starting the backend, open a **second PowerShell terminal**.

The backend should remain running in the first terminal.

Run:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
```

A healthy backend should return:

```text
status
------
healthy
```

This confirms that:

- The FastAPI backend is running.
- Port `8765` is accessible.
- The `/health` endpoint is responding correctly.

---

## 9. Test WebSocket Communication

GhostDesk uses WebSocket communication between the frontend and Python backend.

The WebSocket endpoint is:

```text
ws://127.0.0.1:8765/ws
```

The project includes a WebSocket test script:

```text
websocket_test.py
```

The script connects to the backend, sends a `task:start` message, and listens for the task progress events returned by the backend.

### Run the WebSocket Test

Make sure:

1. The backend is running.
2. The backend virtual environment is activated.
3. You are in the GhostDesk project root.

Run:

```powershell
python websocket_test.py
```

### Expected Successful Output

A successful WebSocket test should produce output similar to:

```text
WebSocket connected successfully!
Sent task:start
Received: {"type":"task:start", ...}
Received: {"type":"task:plan", ...}
Received: {"type":"task:step:start", ...}
Received: {"type":"task:step:done", ...}
Received: {"type":"task:step:start", ...}
Received: {"type":"task:step:done", ...}
Received: {"type":"task:step:start", ...}
Received: {"type":"task:step:done", ...}
Received: {"type":"task:complete", ...}
Task completed successfully!
```

The task IDs, message IDs, and timestamps will be different each time the test is executed.

---

## 10. WebSocket Message Flow

The current backend WebSocket test follows this sequence:

```text
Client
  |
  | task:start
  v
Backend
  |
  | task:start
  v
Task Planning
  |
  | task:plan
  v
Step 1
  |
  | task:step:start
  | task:step:done
  v
Step 2
  |
  | task:step:start
  | task:step:done
  v
Step 3
  |
  | task:step:start
  | task:step:done
  v
Task Completion
  |
  | task:complete
  v
Client
```

### WebSocket Events

| Event | Direction | Purpose |
|---|---|---|
| `task:start` | Client → Server | Starts a new task |
| `task:start` | Server → Client | Confirms task creation |
| `task:plan` | Server → Client | Sends the task plan |
| `task:step:start` | Server → Client | Indicates that a task step has started |
| `task:step:done` | Server → Client | Indicates that a task step has completed |
| `task:complete` | Server → Client | Indicates that the task has completed |
| `status` | Server → Client | Reports backend/task status |

---

## 11. Database Initialization

GhostDesk uses SQLite for local data storage.

The database file is:

```text
ghostdesk.db
```

The database is initialized automatically when the backend starts.

A successful startup includes messages similar to:

```text
Initializing database at: D:\GhostDesk---Desktop-Automation-Agent\ghostdesk.db
Database initialized successfully.
```

No separate database server is required.

---

## 12. Running the Backend Without the Frontend

The backend can be developed and tested independently from the Electron/React application.

The minimum backend workflow is:

```text
Create virtual environment
        |
        v
Activate virtual environment
        |
        v
Install requirements
        |
        v
Start FastAPI backend
        |
        v
Test /health
        |
        v
Test WebSocket
```

The following tests do not require the Electron frontend to be running:

### Health Check

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
```

Expected result:

```text
status
------
healthy
```

### WebSocket Test

```powershell
python websocket_test.py
```

Expected final message:

```text
Task completed successfully!
```

---

## 13. Troubleshooting

### 13.1 `ModuleNotFoundError: No module named 'websockets'`

This error usually means that the backend virtual environment is not activated or that the required dependencies have not been installed in the active environment.

Activate the backend environment:

```powershell
.\backend\.venv\Scripts\Activate.ps1
```

Then verify that the WebSocket package is available:

```powershell
python -c "import websockets; print(websockets.__version__)"
```

If the package is missing, install the backend requirements again:

```powershell
pip install -r backend\requirements.txt
```

---

### 13.2 WebSocket Connection Error

If the WebSocket test cannot connect to:

```text
ws://127.0.0.1:8765/ws
```

make sure the backend is running.

Start the backend with:

```powershell
python backend\main.py
```

Wait until the terminal displays:

```text
Uvicorn running on http://127.0.0.1:8765
```

Then run the test from another terminal:

```powershell
python websocket_test.py
```

---

### 13.3 `ConnectionClosedError: no close frame received or sent`

If the WebSocket client connects successfully but then displays:

```text
websockets.exceptions.ConnectionClosedError:
no close frame received or sent
```

check the terminal where the backend is running.

The backend terminal should be checked for an exception or other error that caused the connection to close.

Restart the backend and run the WebSocket test again after resolving the backend-side error.

---

### 13.4 `[WinError 10048]` — Port 8765 Already in Use

If the backend displays an error similar to:

```text
[Errno 10048] error while attempting to bind on address
('127.0.0.1', 8765)
```

another process is already using port `8765`.

Check which process is using the port:

```powershell
netstat -ano | findstr :8765
```

Example:

```text
TCP    127.0.0.1:8765    0.0.0.0:0    LISTENING    19028
```

The last number is the process ID (PID).

You can identify the process with:

```powershell
Get-Process -Id 19028
```

Replace `19028` with the PID shown on your system.

If another GhostDesk backend instance is already running, stop that instance before starting a new one.

---

### 13.5 FastAPI `on_event` Deprecation Warning

The backend may display a warning similar to:

```text
DeprecationWarning:
on_event is deprecated, use lifespan event handlers instead.
```

This is a deprecation warning and does not prevent the backend from starting.

If the terminal continues with:

```text
Application startup complete.
Uvicorn running on http://127.0.0.1:8765
```

the backend has started successfully.

The warning can be addressed later as a code-maintenance task.

---

## 14. Recommended Development Workflow

For backend development, use two PowerShell terminals.

### Terminal 1 — Backend Server

From the GhostDesk project root:

```powershell
cd D:\GhostDesk---Desktop-Automation-Agent
.\backend\.venv\Scripts\Activate.ps1
python backend\main.py
```

Keep this terminal running.

### Terminal 2 — Backend Tests

From the GhostDesk project root:

```powershell
cd D:\GhostDesk---Desktop-Automation-Agent
.\backend\.venv\Scripts\Activate.ps1
```

Run the health check:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
```

Then run the WebSocket test:

```powershell
python websocket_test.py
```

---

## 15. Quick Setup Reference

For a new development environment, the essential setup commands are:

```powershell
git clone <repository-url>
cd GhostDesk---Desktop-Automation-Agent

python -m venv backend\.venv

.\backend\.venv\Scripts\Activate.ps1

pip install -r backend\requirements.txt

python backend\main.py
```

In a second PowerShell terminal:

```powershell
cd D:\GhostDesk---Desktop-Automation-Agent
.\backend\.venv\Scripts\Activate.ps1

Invoke-RestMethod http://127.0.0.1:8765/health

python websocket_test.py
```

---

## 16. Backend Verification Checklist

Use this checklist to verify that the GhostDesk backend is correctly configured:

- [ ] Python 3.13+ is installed.
- [ ] The GhostDesk repository is available locally.
- [ ] The backend virtual environment has been created.
- [ ] The backend virtual environment is activated.
- [ ] Dependencies from `backend/requirements.txt` are installed.
- [ ] `backend/main.py` starts successfully.
- [ ] The SQLite database initializes successfully.
- [ ] The backend is running on port `8765`.
- [ ] `/health` returns `healthy`.
- [ ] The WebSocket connection succeeds.
- [ ] `task:start` is received.
- [ ] `task:plan` is returned.
- [ ] Task step events are returned.
- [ ] `task:complete` is returned.
- [ ] The WebSocket test prints `Task completed successfully!`.

When all applicable checks pass, the GhostDesk Python backend is ready for independent development and integration with the frontend.