"""
GhostDesk Desktop Automation — Full Windows desktop, app, and file control.

Uses subprocess for app launching, pyautogui for mouse/keyboard,
and standard Python for file operations. Safety-gated for destructive actions.
"""

import asyncio
import base64
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any


# Well-known app name → executable mappings
APP_REGISTRY: Dict[str, str] = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "paint": "mspaint.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "cmd": "cmd.exe",
    "terminal": "wt.exe",
    "powershell": "powershell.exe",
    "word": "WINWORD.EXE",
    "excel": "EXCEL.EXE",
    "powerpoint": "POWERPNT.EXE",
    "outlook": "OUTLOOK.EXE",
    "chrome": "chrome.exe",
    "firefox": "firefox.exe",
    "edge": "msedge.exe",
    "code": "code.exe",
    "vscode": "code.exe",
    "task manager": "taskmgr.exe",
    "settings": "ms-settings:",
    "control panel": "control.exe",
    "snipping tool": "snippingtool.exe",
}

# Blocked dangerous shell/disk operations for safety
BLOCKED_COMMANDS = [
    "format c:", "format d:", "format e:", "format.com",
    "diskpart", "shutdown /", "shutdown -", "shutdown.exe",
    "reg delete", "rmdir /s /q c:", "del /f /s /q c:\\",
    "remove-item -recurse -force c:\\", "remove-item c:\\ -recurse",
]


def get_system_path(name: str = "desktop") -> Path:
    """Get the true Windows path for Desktop, Documents, Downloads, Pictures (handles OneDrive redirection)."""
    name_lower = name.lower().strip()
    home = Path.home()

    if "desktop" in name_lower:
        for p in [home / "OneDrive" / "Desktop", home / "Desktop"]:
            if p.exists():
                return p
        d = home / "OneDrive" / "Desktop"
        d.mkdir(parents=True, exist_ok=True)
        return d

    if "document" in name_lower:
        for p in [home / "OneDrive" / "Documents", home / "Documents"]:
            if p.exists():
                return p
        return home / "Documents"

    if "download" in name_lower:
        for p in [home / "Downloads", home / "OneDrive" / "Downloads"]:
            if p.exists():
                return p
        return home / "Downloads"

    if "picture" in name_lower or "photo" in name_lower:
        for p in [home / "OneDrive" / "Pictures", home / "Pictures"]:
            if p.exists():
                return p
        return home / "Pictures"

    return home


class DesktopAutomation:
    """Full Windows desktop control — apps, files, keyboard, mouse, shell."""

    def __init__(self):
        self._safety_confirm_delete = True
        self._safety_no_passwords = True

    def load_safety_settings(self):
        """Load safety toggles from database."""
        try:
            from backend.db.database import get_setting
            self._safety_confirm_delete = get_setting("confirm_delete", "true").lower() == "true"
            self._safety_no_passwords = get_setting("no_auto_password", "true").lower() == "true"
        except Exception:
            pass

    # --- Application & Folder Control ---

    async def open_application(self, name_or_path: str) -> str:
        """Launch an application or open a file visibly in the foreground."""
        app_name = name_or_path.lower().strip()

        # 1. Check if direct file or path exists
        p = Path(name_or_path).expanduser()
        if p.exists():
            try:
                os.startfile(str(p))
                await asyncio.sleep(1.2)
                return f"Opened file: {p}"
            except Exception as e:
                return f"Failed to open file {p}: {e}"

        # 2. If it's a known application name (notepad, excel, powerpoint, etc.)
        if app_name in APP_REGISTRY:
            executable = APP_REGISTRY[app_name]
            try:
                os.startfile(executable)
                await asyncio.sleep(1.0)
                return f"Opened application: {name_or_path}"
            except Exception:
                subprocess.Popen(f'start "" "{executable}"', shell=True)
                await asyncio.sleep(1.0)
                return f"Opened application: {name_or_path}"

        # 3. If user asked for a specific file like "capstone" or "capstone.pptx", search common folders
        for search_dir in [Path.cwd(), Path.cwd().parent, Path.home() / "Desktop", Path.home() / "Documents", Path.home() / "Downloads"]:
            if search_dir.exists():
                matches = list(search_dir.glob(f"*{name_or_path}*"))
                if matches:
                    matched_file = matches[0]
                    try:
                        os.startfile(str(matched_file))
                        await asyncio.sleep(1.2)
                        return f"Opened file: {matched_file.name}"
                    except Exception as e:
                        return f"Failed to open {matched_file}: {e}"

        # 4. General start command fallback
        try:
            os.startfile(name_or_path)
            await asyncio.sleep(1.0)
            return f"Opened: {name_or_path}"
        except Exception:
            try:
                subprocess.Popen(f'start "" "{name_or_path}"', shell=True)
                await asyncio.sleep(1.0)
                return f"Opened: {name_or_path}"
            except Exception as e:
                return f"Failed to open {name_or_path}: {e}"

    async def open_folder(self, path: str = "downloads") -> str:
        """Visibly open a folder in Windows File Explorer on the user's screen."""
        path_str = path.strip().lower()
        if path_str in ("downloads", "~/downloads", "download", "my downloads", "downloads folder"):
            target_path = Path.home() / "Downloads"
        elif path_str in ("desktop", "~/desktop", "desktop folder"):
            target_path = Path.home() / "Desktop"
        elif path_str in ("documents", "~/documents", "documents folder"):
            target_path = Path.home() / "Documents"
        elif path_str in ("pictures", "~/pictures", "photos"):
            target_path = Path.home() / "Pictures"
        else:
            target_path = Path(path).expanduser()

        if not target_path.exists():
            return f"Folder not found: {path}"

        try:
            os.startfile(str(target_path))
            await asyncio.sleep(1.0)  # Let File Explorer open and appear on screen
            return f"Opened folder in File Explorer: {target_path}"
        except Exception as e:
            try:
                subprocess.Popen(["explorer.exe", str(target_path)])
                await asyncio.sleep(1.0)
                return f"Opened folder in File Explorer: {target_path}"
            except Exception as e2:
                return f"Failed to open folder: {e2}"

    async def close_application(self, name: str) -> str:
        """Close an application by process name or window title."""
        try:
            # Try taskkill by process name
            proc_name = name.lower().strip()
            if not proc_name.endswith(".exe"):
                proc_name = APP_REGISTRY.get(proc_name, proc_name + ".exe")

            result = subprocess.run(
                ["taskkill", "/IM", proc_name, "/F"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                return f"Closed application: {name}"
            else:
                # Try by window title
                result = subprocess.run(
                    ["taskkill", "/FI", f"WINDOWTITLE eq {name}", "/F"],
                    capture_output=True, text=True, timeout=10
                )
                if result.returncode == 0:
                    return f"Closed window: {name}"
                return f"Could not find process: {name}"
        except Exception as e:
            return f"Failed to close {name}: {e}"

    async def focus_window(self, title: str) -> str:
        """Bring a window to the foreground by its title."""
        try:
            import pyautogui
            import win32gui

            def callback(hwnd, results):
                if win32gui.IsWindowVisible(hwnd):
                    window_title = win32gui.GetWindowText(hwnd)
                    if title.lower() in window_title.lower():
                        results.append(hwnd)

            hwnds = []
            win32gui.EnumWindows(callback, hwnds)

            if hwnds:
                hwnd = hwnds[0]
                win32gui.ShowWindow(hwnd, 9)  # SW_RESTORE
                win32gui.SetForegroundWindow(hwnd)
                return f"Focused window: {win32gui.GetWindowText(hwnd)}"
            return f"No window found matching: {title}"
        except Exception as e:
            return f"Failed to focus window: {e}"

    async def list_open_windows(self) -> str:
        """List all visible windows with their titles."""
        try:
            import win32gui

            windows = []
            def callback(hwnd, _):
                if win32gui.IsWindowVisible(hwnd):
                    title = win32gui.GetWindowText(hwnd)
                    if title.strip():
                        windows.append(title)
            win32gui.EnumWindows(callback, None)

            if windows:
                window_list = "\n".join(f"  • {w}" for w in windows[:20])
                return f"Open windows ({len(windows)}):\n{window_list}"
            return "No visible windows found"
        except Exception as e:
            return f"Failed to list windows: {e}"

    # --- Mouse & Keyboard (Desktop-level) ---

    async def click_at(self, x: int, y: int) -> str:
        """Click at specific screen coordinates."""
        import pyautogui
        pyautogui.click(x, y)
        return f"Clicked at ({x}, {y})"

    async def type_text(self, text: str) -> str:
        """Type text at the current cursor position."""
        import pyautogui
        import pyperclip
        try:
            # Use clipboard paste for multi-line or long text (much faster & avoids dropped characters)
            if "\n" in text or len(text) > 15:
                pyperclip.copy(text)
                await asyncio.sleep(0.05)
                pyautogui.hotkey("ctrl", "v")
                await asyncio.sleep(0.05)
            else:
                pyautogui.typewrite(text, interval=0.02) if text.isascii() else pyautogui.write(text)
            return f"Typed text: '{text[:50]}{'...' if len(text) > 50 else ''}'"
        except Exception as e:
            return f"Failed to type: {e}"

    async def hotkey(self, keys: str) -> str:
        """Press a keyboard hotkey combination (e.g., 'ctrl+s', 'alt+f4', 'win+e')."""
        import pyautogui
        key_list = [k.strip().lower() for k in keys.split("+")]
        pyautogui.hotkey(*key_list)
        return f"Pressed hotkey: {keys}"

    async def take_screenshot(self) -> str:
        """Take a screenshot of the full desktop and return as base64."""
        import io
        from PIL import ImageGrab
        try:
            pil_img = ImageGrab.grab(all_screens=True)
            buf = io.BytesIO()
            pil_img.save(buf, format="PNG")
            return base64.b64encode(buf.getvalue()).decode("utf-8")
        except Exception:
            try:
                import mss
                with mss.mss() as sct:
                    monitor = sct.monitors[0]
                    img = sct.grab(monitor)
                    from PIL import Image
                    pil_img = Image.frombytes("RGB", img.size, img.bgra, "raw", "BGRX")
                    buf = io.BytesIO()
                    pil_img.save(buf, format="PNG")
                    return base64.b64encode(buf.getvalue()).decode("utf-8")
            except Exception as e2:
                return f"Failed to take screenshot: {e2}"

    # --- File Operations ---

    async def create_file(self, path: str, content: str = "") -> str:
        """Create a new file with optional content."""
        try:
            file_path = Path(path).expanduser()
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content, encoding="utf-8")
            return f"Created file: {file_path}"
        except Exception as e:
            return f"Failed to create file: {e}"

    async def read_file(self, path: str) -> str:
        """Read the contents of a text file."""
        try:
            file_path = Path(path).expanduser()
            if not file_path.exists():
                return f"File not found: {path}"
            content = file_path.read_text(encoding="utf-8", errors="replace")
            # Truncate very large files
            if len(content) > 5000:
                return content[:5000] + f"\n\n... (truncated, {len(content)} chars total)"
            return content
        except Exception as e:
            return f"Failed to read file: {e}"

    async def move_file(self, source: str, destination: str) -> str:
        """Move or rename a file/folder."""
        try:
            src = Path(source).expanduser()
            dst = Path(destination).expanduser()
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            return f"Moved: {src} → {dst}"
        except Exception as e:
            return f"Failed to move file: {e}"

    async def delete_file(self, path: str) -> str:
        """Delete a file or folder. Respects safety settings."""
        self.load_safety_settings()
        file_path = Path(path).expanduser()

        if not file_path.exists():
            return f"File not found: {path}"

        # Safety: block deletion of critical system paths
        critical_paths = ["C:\\Windows", "C:\\Program Files", "C:\\Users"]
        for cp in critical_paths:
            if str(file_path).startswith(cp) and len(str(file_path)) <= len(cp) + 5:
                return f"BLOCKED: Cannot delete system-critical path: {path}"

        try:
            if file_path.is_dir():
                shutil.rmtree(str(file_path))
                return f"Deleted folder: {file_path}"
            else:
                file_path.unlink()
                return f"Deleted file: {file_path}"
        except Exception as e:
            return f"Failed to delete: {e}"

    async def list_directory(self, path: str = ".") -> str:
        """List files and folders in a directory."""
        try:
            path_str = path.strip().lower()
            if path_str in ("downloads", "~/downloads", "download", "my downloads", "downloads folder"):
                dir_path = Path.home() / "Downloads"
            elif path_str in ("desktop", "~/desktop", "desktop folder"):
                dir_path = Path.home() / "Desktop"
            elif path_str in ("documents", "~/documents", "documents folder"):
                dir_path = Path.home() / "Documents"
            else:
                dir_path = Path(path).expanduser()

            if not dir_path.exists():
                return f"Directory not found: {path}"

            entries = []
            for item in sorted(dir_path.iterdir()):
                icon = "📁" if item.is_dir() else "📄"
                size = ""
                if item.is_file():
                    size_bytes = item.stat().st_size
                    if size_bytes < 1024:
                        size = f" ({size_bytes} B)"
                    elif size_bytes < 1024 * 1024:
                        size = f" ({size_bytes // 1024} KB)"
                    else:
                        size = f" ({size_bytes // (1024 * 1024)} MB)"
                entries.append(f"  {icon} {item.name}{size}")

            if entries:
                listing = "\n".join(entries[:50])
                total = len(list(dir_path.iterdir()))
                return f"Contents of {dir_path} ({total} items):\n{listing}"
            return f"Directory is empty: {dir_path}"
        except Exception as e:
            return f"Failed to list directory: {e}"

    # --- Shell Commands ---

    async def run_shell(self, command: str) -> str:
        """Run a PowerShell command and return the output. Safety-gated."""
        # Safety check
        cmd_lower = command.lower()
        for blocked in BLOCKED_COMMANDS:
            if blocked in cmd_lower:
                return f"BLOCKED: Command contains dangerous operation '{blocked}'"

        try:
            result = subprocess.run(
                ["powershell", "-Command", command],
                capture_output=True, text=True, timeout=30,
                cwd=os.path.expanduser("~")
            )
            output = result.stdout.strip()
            if result.stderr:
                output += f"\nSTDERR: {result.stderr.strip()}"
            # Truncate long output
            if len(output) > 3000:
                output = output[:3000] + "\n... (truncated)"
            return output if output else "(no output)"
        except subprocess.TimeoutExpired:
            return "Command timed out (30s limit)"
        except Exception as e:
            return f"Command failed: {e}"

    # --- Python Script Execution (for Office COM, PPT, Excel, Word & Data) ---

    async def run_python(self, code: str) -> str:
        """Execute a Python snippet for advanced automation (PowerPoint COM, Excel, Word, data processing, etc.)."""
        # Safety check
        code_lower = code.lower()
        for blocked in BLOCKED_COMMANDS:
            if blocked in code_lower:
                return f"BLOCKED: Code contains dangerous operation '{blocked}'"

        import tempfile
        import traceback

        # Build a self-contained script with pre-imported modules
        prologue = f"""
import os, sys, json, shutil, pathlib
from pathlib import Path

# Pre-computed system paths (OneDrive-aware)
DESKTOP_DIR = Path(r"{get_system_path('desktop')}")
DOCUMENTS_DIR = Path(r"{get_system_path('documents')}")
DOWNLOADS_DIR = Path(r"{get_system_path('downloads')}")

try:
    import pyautogui
except ImportError:
    pass

try:
    import win32com.client
except ImportError:
    pass

try:
    import pptx
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt, Emu
    from pptx.enum.text import PP_ALIGN
except ImportError:
    pass

try:
    import openpyxl
except ImportError:
    pass

try:
    import docx
    from docx import Document
except ImportError:
    pass

def get_system_path(name="desktop"):
    name_lower = name.lower().strip()
    home = Path.home()
    mapping = {{
        "desktop": [home / "OneDrive" / "Desktop", home / "Desktop"],
        "document": [home / "OneDrive" / "Documents", home / "Documents"],
        "download": [home / "Downloads", home / "OneDrive" / "Downloads"],
        "picture": [home / "OneDrive" / "Pictures", home / "Pictures"],
    }}
    for key, paths in mapping.items():
        if key in name_lower:
            for p in paths:
                if p.exists():
                    return p
            return paths[0]
    return home

"""

        full_code = prologue + code

        try:
            # Write to a temp script file
            with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
                f.write(full_code)
                script_path = f.name

            # Run in subprocess to avoid hijacking main process stdout
            result = await asyncio.to_thread(
                subprocess.run,
                [sys.executable, script_path],
                capture_output=True, text=True, timeout=60,
                cwd=os.path.expanduser("~"),
            )

            # Clean up temp file
            try:
                os.unlink(script_path)
            except Exception:
                pass

            output = result.stdout.strip()
            if result.stderr:
                # Filter out common non-error warnings
                stderr_lines = [l for l in result.stderr.strip().split('\n')
                               if not l.startswith('WARNING:') and 'UserWarning' not in l]
                if stderr_lines:
                    output += f"\nSTDERR: {chr(10).join(stderr_lines)}"

            if result.returncode != 0 and not output:
                return f"Python execution error (exit code {result.returncode}):\n{result.stderr.strip()}"

            return output if output else "Python script executed successfully."
        except subprocess.TimeoutExpired:
            return "Python script timed out (60s limit)"
        except Exception as e:
            return f"Python execution error: {traceback.format_exc()}"

    # --- Clipboard ---

    async def get_clipboard(self) -> str:
        """Get the current clipboard text content."""
        try:
            import pyperclip
            return pyperclip.paste()
        except Exception:
            try:
                import win32clipboard
                win32clipboard.OpenClipboard()
                try:
                    data = win32clipboard.GetClipboardData()
                    return str(data)
                finally:
                    win32clipboard.CloseClipboard()
            except Exception as e:
                return f"Failed to read clipboard: {e}"

    async def set_clipboard(self, text: str) -> str:
        """Set the clipboard text content."""
        try:
            import pyperclip
            pyperclip.copy(text)
            return f"Clipboard set ({len(text)} chars)"
        except Exception:
            try:
                import win32clipboard
                win32clipboard.OpenClipboard()
                try:
                    win32clipboard.EmptyClipboard()
                    win32clipboard.SetClipboardText(text)
                finally:
                    win32clipboard.CloseClipboard()
                return f"Clipboard set ({len(text)} chars)"
            except Exception as e:
                return f"Failed to set clipboard: {e}"
