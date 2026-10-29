"""
GhostDesk Screen Context — Captures the user's live desktop state.

Provides foreground app detection, window title, and live screenshot
so the AI planner knows WHAT the user is currently working on.
"""

import asyncio
import base64
import io
import os
from typing import Dict, Any, Optional


async def get_foreground_window_info() -> Dict[str, str]:
    """Get the currently focused window's title and process name.

    If the foreground window is GhostDesk itself (electron.exe), we walk the
    Z-order to find the PREVIOUS active window — the app the user was actually
    working in before switching to GhostDesk to type a command.
    """
    try:
        import win32gui
        import win32process
        import win32con
        import psutil

        def _window_info(hwnd):
            """Extract process info from a window handle."""
            title = win32gui.GetWindowText(hwnd)
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            try:
                proc = psutil.Process(pid)
                return {
                    "window_title": title,
                    "process_name": proc.name(),
                    "exe_path": proc.exe(),
                    "pid": pid,
                }
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                return {
                    "window_title": title,
                    "process_name": "unknown",
                    "exe_path": "",
                    "pid": pid,
                }

        # Processes that ARE GhostDesk — skip these to find the real user app
        GHOSTDESK_PROCESSES = {"electron.exe", "ghostdesk.exe"}

        hwnd = win32gui.GetForegroundWindow()
        info = _window_info(hwnd)

        # If the foreground is GhostDesk itself, find the previous app in Z-order
        if info["process_name"].lower() in GHOSTDESK_PROCESSES:
            next_hwnd = win32gui.GetWindow(hwnd, win32con.GW_HWNDNEXT)
            attempts = 0
            while next_hwnd and attempts < 50:
                # Only consider visible, titled windows
                if (win32gui.IsWindowVisible(next_hwnd) and
                    win32gui.GetWindowText(next_hwnd)):
                    candidate = _window_info(next_hwnd)
                    if candidate["process_name"].lower() not in GHOSTDESK_PROCESSES:
                        return candidate
                next_hwnd = win32gui.GetWindow(next_hwnd, win32con.GW_HWNDNEXT)
                attempts += 1

        return info
    except ImportError:
        return {
            "window_title": "",
            "process_name": "unknown",
            "exe_path": "",
            "pid": 0,
        }
    except Exception as e:
        return {
            "window_title": f"Error: {e}",
            "process_name": "unknown",
            "exe_path": "",
            "pid": 0,
        }


# Map process names (lowercased) to human-friendly app names
PROCESS_FRIENDLY_NAMES = {
    "mspaint.exe": "Microsoft Paint",
    "notepad.exe": "Notepad",
    "winword.exe": "Microsoft Word",
    "excel.exe": "Microsoft Excel",
    "powerpnt.exe": "Microsoft PowerPoint",
    "chrome.exe": "Google Chrome",
    "msedge.exe": "Microsoft Edge",
    "firefox.exe": "Mozilla Firefox",
    "explorer.exe": "File Explorer",
    "code.exe": "VS Code",
    "calc.exe": "Calculator",
    "cmd.exe": "Command Prompt",
    "powershell.exe": "PowerShell",
    "wt.exe": "Windows Terminal",
    "outlook.exe": "Microsoft Outlook",
    "taskmgr.exe": "Task Manager",
    "snippingtool.exe": "Snipping Tool",
}


def get_friendly_app_name(process_name: str) -> str:
    """Convert process name to a human-friendly name (case-insensitive)."""
    if not process_name:
        return "Desktop"
    p_lower = process_name.lower()
    return PROCESS_FRIENDLY_NAMES.get(p_lower, process_name.replace(".exe", "").title())


async def take_live_screenshot() -> Optional[str]:
    """Capture a screenshot of the user's actual desktop as base64 PNG."""
    try:
        from PIL import ImageGrab

        def _capture():
            try:
                import ctypes
                user32 = ctypes.windll.user32
                desk = user32.OpenInputDesktop(0, False, 0x01FF)
                if desk:
                    user32.SetThreadDesktop(desk)
            except Exception:
                pass
            img = ImageGrab.grab(all_screens=False)  # Primary monitor only for speed
            # Resize for efficiency (max 1280px wide)
            if img.width > 1280:
                ratio = 1280 / img.width
                new_size = (1280, int(img.height * ratio))
                img = img.resize(new_size)
            buf = io.BytesIO()
            img.save(buf, format="PNG", optimize=True)
            return base64.b64encode(buf.getvalue()).decode("utf-8")

        return await asyncio.to_thread(_capture)
    except Exception as e:
        print(f"Screenshot capture failed: {e}")
        return None


class ScreenContext:
    """Captures the user's live desktop context for AI planning."""

    async def get_context(self, include_screenshot: bool = False) -> Dict[str, Any]:
        """Get current desktop state — foreground app, window title, and optional screenshot.

        Args:
            include_screenshot: If True, captures a live screenshot (slower but useful for vision).

        Returns:
            Dictionary with foreground_app, window_title, friendly_name, and optionally screenshot_b64.
        """
        window_info = await get_foreground_window_info()

        context = {
            "foreground_app": window_info["process_name"],
            "window_title": window_info["window_title"],
            "friendly_name": get_friendly_app_name(window_info["process_name"]),
            "pid": window_info["pid"],
        }

        if include_screenshot:
            screenshot = await take_live_screenshot()
            if screenshot:
                context["screenshot_b64"] = screenshot

        return context
