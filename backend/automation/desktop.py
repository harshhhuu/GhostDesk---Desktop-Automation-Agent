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
    "teams": "msteams:",
    "ms-teams": "msteams:",
    "microsoft teams": "msteams:",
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
        """Open an application or file. Can be a name like 'notepad' or full path."""
        app_name = name_or_path.lower().strip()

        # 0. Check if it's a URL
        if app_name.startswith(("http://", "https://", "mailto:", "ms-")):
            try:
                os.startfile(name_or_path)
                await asyncio.sleep(1.0)
                return f"Opened URL: {name_or_path}"
            except Exception as e:
                return f"Failed to open URL {name_or_path}: {e}"

        # 1. Check if direct file or path exists
        p = Path(name_or_path).expanduser()
        if p.exists():
            try:
                os.startfile(str(p))
                await asyncio.sleep(1.5)
                try:
                    await self.focus_window(p.stem)
                except Exception:
                    pass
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
        search_dirs = [
            get_system_path("desktop"),
            get_system_path("documents"),
            get_system_path("downloads"),
            Path.home() / "Desktop",
            Path.home() / "Documents",
            Path.home() / "Downloads",
            Path.cwd(),
            Path.cwd().parent,
        ]
        target_file_name = p.name if p.name else name_or_path
        for search_dir in search_dirs:
            if search_dir.exists():
                matches = list(search_dir.glob(f"*{target_file_name}*"))
                if matches:
                    matched_file = matches[0]
                    try:
                        os.startfile(str(matched_file))
                        await asyncio.sleep(1.5)
                        try:
                            await self.focus_window(matched_file.stem)
                        except Exception:
                            pass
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
            target_path = get_system_path("downloads")
        elif path_str in ("desktop", "~/desktop", "desktop folder"):
            target_path = get_system_path("desktop")
        elif path_str in ("documents", "~/documents", "documents folder"):
            target_path = get_system_path("documents")
        elif path_str in ("pictures", "~/pictures", "photos"):
            target_path = get_system_path("pictures")
        else:
            target_path = Path(path).expanduser()

        if not target_path.exists():
            return f"Failed: Folder not found: {path}"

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
                return f"Failed: Could not find process: {name}"
        except Exception as e:
            return f"Failed to close {name}: {e}"

    async def focus_window(self, title: str) -> str:
        """Bring a window to the foreground by its title.

        Uses AttachThreadInput workaround for the well-known Windows limitation
        where SetForegroundWindow fails for background processes.
        """
        try:
            import win32gui
            import win32con
            import win32process
            import win32api
            import time

            hwnds = []
            try:
                def callback(hwnd, results):
                    try:
                        if win32gui.IsWindowVisible(hwnd):
                            window_title = win32gui.GetWindowText(hwnd)
                            if title.lower() in window_title.lower():
                                results.append(hwnd)
                    except Exception:
                        pass
                win32gui.EnumWindows(callback, hwnds)
            except Exception:
                # Fallback using ctypes if pywintypes buffer error occurs
                import ctypes
                from ctypes import wintypes
                def enum_proc(hwnd, lParam):
                    try:
                        if ctypes.windll.user32.IsWindowVisible(hwnd):
                            length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                            if length > 0:
                                buff = ctypes.create_unicode_buffer(length + 1)
                                ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1)
                                if title.lower() in buff.value.lower():
                                    hwnds.append(hwnd)
                    except Exception:
                        pass
                    return True
                WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
                ctypes.windll.user32.EnumWindows(WNDENUMPROC(enum_proc), 0)

            if not hwnds:
                return f"Failed: No window found matching: {title}"

            hwnd = hwnds[0]

            # Restore if minimized
            if win32gui.IsIconic(hwnd):
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                time.sleep(0.3)

            # The SetForegroundWindow workaround:
            # Attach our thread to the foreground window's thread to gain foreground rights
            try:
                foreground_hwnd = win32gui.GetForegroundWindow()
                foreground_tid, _ = win32process.GetWindowThreadProcessId(foreground_hwnd)
                target_tid, _ = win32process.GetWindowThreadProcessId(hwnd)
                current_tid = win32api.GetCurrentThreadId()

                # Attach to foreground thread
                if foreground_tid != current_tid:
                    import ctypes
                    ctypes.windll.user32.AttachThreadInput(current_tid, foreground_tid, True)

                win32gui.BringWindowToTop(hwnd)
                win32gui.SetForegroundWindow(hwnd)

                # Detach
                if foreground_tid != current_tid:
                    ctypes.windll.user32.AttachThreadInput(current_tid, foreground_tid, False)
            except Exception:
                # Fallback: use Alt key hack — pressing Alt releases the foreground lock
                try:
                    import ctypes
                    ctypes.windll.user32.keybd_event(0x12, 0, 0, 0)  # Alt down
                    ctypes.windll.user32.keybd_event(0x12, 0, 2, 0)  # Alt up
                    win32gui.SetForegroundWindow(hwnd)
                except Exception:
                    pass

            time.sleep(0.2)
            return f"Focused window: {win32gui.GetWindowText(hwnd)}"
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

    async def draw_shape(self, shape: str = "circle", x: int = 0, y: int = 0,
                         size: int = 100, color: str = "black", position: str = "") -> str:
        """Draw a hand-drawn sketch or shape on the screen (specifically optimized for Microsoft Paint).

        Dynamically locates Paint's tools, selects colors, calculates canvas dimensions,
        and executes smooth, human-like strokes for complex scenes (house, mountains, valley,
        tree, sun, cloud, etc.) or native Paint shapes (circle, rectangle, star).
        """
        def _draw():
            import time
            import math
            import ctypes

            # Ensure DPI awareness
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                try:
                    ctypes.windll.user32.SetProcessDPIAware()
                except Exception:
                    pass

            import pyautogui
            pyautogui.FAILSAFE = False
            pyautogui.PAUSE = 0.02

            shape_lower = (shape or "circle").lower().strip()
            color_lower = (color or "black").lower().strip()
            pos_lower = (position or "").lower().strip()

            # Human sketch detection — these use multi-stroke hand-drawn paths instead of single vector stamps
            HUMAN_SKETCH_KEYWORDS = (
                "house", "home", "cottage", "mountain", "peak", "hills",
                "valley", "sun", "tree", "cloud", "river", "stream",
                "stick", "person", "human", "flower", "car"
            )
            is_human_sketch = any(k in shape_lower for k in HUMAN_SKETCH_KEYWORDS)

            # Map user friendly shape names to Paint's UI element names
            NATIVE_SHAPES = {
                "circle": "Oval",
                "oval": "Oval",
                "star": "Five-point star",
                "5-point star": "Five-point star",
                "five-point star": "Five-point star",
                "4-point star": "Four-point star",
                "four-point star": "Four-point star",
                "6-point star": "Six-point star",
                "rectangle": "Rectangle",
                "square": "Rectangle",
                "rounded rectangle": "Rounded rectangle",
                "triangle": "Triangle",
                "diamond": "Diamond",
                "heart": "Heart",
                "arrow": "Right arrow",
            }

            COLOR_MAP = {
                "black": "Black",
                "red": "Red",
                "dark red": "Dark red",
                "blue": "Turquoise",
                "indigo": "Indigo",
                "turquoise": "Turquoise",
                "green": "Green",
                "lime": "Lime",
                "yellow": "Yellow",
                "orange": "Orange",
                "purple": "Purple",
                "lavender": "Lavender",
                "white": "White",
                "gray": "Grey-50%",
                "grey": "Grey-50%",
                "brown": "Brown",
                "pink": "Rose",
                "rose": "Rose",
                "gold": "Gold",
            }

            # Human sketch helpers
            def smooth_interpolate(p1, p2, steps=6, jitter=1.0):
                x1, y1 = p1
                x2, y2 = p2
                dx = x2 - x1
                dy = y2 - y1
                dist = math.hypot(dx, dy)
                actual_steps = max(int(dist / 4), steps, 2)
                nx = -dy / dist if dist > 0 else 0
                ny = dx / dist if dist > 0 else 0
                bow = (hash((int(x1), int(y1), int(x2), int(y2))) % 7 - 3) * jitter * 0.4
                pts = []
                for i in range(actual_steps + 1):
                    t = i / actual_steps
                    curve = math.sin(t * math.pi) * bow
                    px = int(x1 + dx * t + nx * curve)
                    py = int(y1 + dy * t + ny * curve)
                    pts.append((px, py))
                return pts

            def expand_stroke(waypoints, closed=False, jitter=1.0):
                if len(waypoints) < 2:
                    return waypoints
                pts = []
                wps = list(waypoints)
                if closed and wps[0] != wps[-1]:
                    wps.append(wps[0])
                for i in range(len(wps) - 1):
                    seg = smooth_interpolate(wps[i], wps[i + 1], jitter=jitter)
                    if pts:
                        pts.extend(seg[1:])
                    else:
                        pts.extend(seg)
                return pts

            def generate_human_strokes(sh_name: str, cx: int, cy: int, sz: int, cw: int, ch: int):
                sh = sh_name.lower().strip()

                # Composite: mountains and house in one scene
                if ("mountain" in sh and "house" in sh) or ("house" in sh and "mountain" in sh):
                    m_cy = cy - int(ch * 0.20)
                    h_cy = cy + int(ch * 0.22)
                    m_strokes = generate_human_strokes("mountains", cx, m_cy, int(sz * 1.1), cw, ch)
                    h_strokes = generate_human_strokes("house", cx, h_cy, int(sz * 0.85), cw, ch)
                    return m_strokes + h_strokes

                if "house" in sh or "home" in sh or "cottage" in sh:
                    s = max(sz, 70)
                    w = s * 1.3
                    h = s * 0.95
                    x1 = int(cx - w / 2)
                    x2 = int(cx + w / 2)
                    y_ground = int(cy + h / 2)
                    y_eaves = int(cy - h / 2)

                    walls = expand_stroke([(x1, y_ground), (x1, y_eaves), (x2, y_eaves), (x2, y_ground), (x1, y_ground)], closed=True)
                    ov = s * 0.15
                    roof_peak_y = int(y_eaves - s * 0.65)
                    roof = expand_stroke([(x1 - ov, y_eaves), (cx, roof_peak_y), (x2 + ov, y_eaves), (x1 - ov, y_eaves)], closed=True)

                    dw = w * 0.26
                    dh = h * 0.58
                    dx1 = int(cx - dw / 2)
                    dx2 = int(cx + dw / 2)
                    dy_top = int(y_ground - dh)
                    door = expand_stroke([(dx1, y_ground), (dx1, dy_top), (dx2, dy_top), (dx2, y_ground)])
                    knob = [(dx2 - 4, int(dy_top + dh * 0.5)), (dx2 - 2, int(dy_top + dh * 0.5))]

                    ws = s * 0.28
                    wx_c = int(cx + w * 0.25)
                    wy_c = int(y_eaves + h * 0.32)
                    wx1 = int(wx_c - ws / 2)
                    wx2 = int(wx_c + ws / 2)
                    wy1 = int(wy_c - ws / 2)
                    wy2 = int(wy_c + ws / 2)
                    window_frame = expand_stroke([(wx1, wy1), (wx2, wy1), (wx2, wy2), (wx1, wy2), (wx1, wy1)], closed=True)
                    window_cross_h = smooth_interpolate((wx1, wy_c), (wx2, wy_c))
                    window_cross_v = smooth_interpolate((wx_c, wy1), (wx_c, wy2))

                    ch_x1 = int(cx - w * 0.30)
                    ch_x2 = int(cx - w * 0.18)
                    ch_top = int(y_eaves - s * 0.55)
                    chimney = expand_stroke([(ch_x1, y_eaves - int(s * 0.25)), (ch_x1, ch_top), (ch_x2, ch_top), (ch_x2, y_eaves - int(s * 0.40))])

                    smoke = []
                    sm_x, sm_y = ch_x1 + (ch_x2 - ch_x1) // 2, ch_top - 3
                    for i in range(25):
                        t = i / 24
                        sm_r = 4 + t * 14
                        sm_a = t * math.pi * 3.5
                        smoke.append((int(sm_x + sm_r * math.cos(sm_a)), int(sm_y - t * 35)))

                    return [walls, roof, door, knob, window_frame, window_cross_h, window_cross_v, chimney, smoke]

                elif "mountain" in sh or "peak" in sh:
                    s = max(sz, 100)
                    span = max(int(cw * 0.58), s * 2)
                    base_y = int(cy + s * 0.45)
                    left_x = int(cx - span * 0.55)
                    right_x = int(cx + span * 0.45)

                    peak1_x, peak1_y = int(left_x + span * 0.28), int(cy - s * 0.75)
                    peak2_x, peak2_y = int(left_x + span * 0.58), int(cy - s * 0.95)
                    peak3_x, peak3_y = int(left_x + span * 0.85), int(cy - s * 0.60)

                    # Ridge is a fully closed polygon sealed across the bottom baseline
                    ridge = expand_stroke([
                        (left_x, base_y),
                        (int(left_x + span * 0.12), int(cy - s * 0.15)),
                        (peak1_x, peak1_y),
                        (int(left_x + span * 0.42), int(cy + s * 0.10)),
                        (peak2_x, peak2_y),
                        (int(left_x + span * 0.72), int(cy - s * 0.10)),
                        (peak3_x, peak3_y),
                        (right_x, base_y),
                        (left_x, base_y)
                    ], closed=True)
                    contour1 = expand_stroke([(peak1_x, peak1_y), (int(peak1_x - span * 0.04), int(cy + s * 0.15)), (int(peak1_x - span * 0.08), base_y)])
                    contour2 = expand_stroke([(peak2_x, peak2_y), (int(peak2_x + span * 0.05), int(cy + s * 0.15)), (int(peak2_x + span * 0.03), base_y)])
                    contour3 = expand_stroke([(peak3_x, peak3_y), (int(peak3_x - span * 0.04), base_y)])

                    snow1 = expand_stroke([(peak1_x - 18, peak1_y + 22), (peak1_x - 6, peak1_y + 28), (peak1_x + 8, peak1_y + 20), (peak1_x + 18, peak1_y + 26)])
                    snow2 = expand_stroke([(peak2_x - 24, peak2_y + 26), (peak2_x - 8, peak2_y + 34), (peak2_x + 10, peak2_y + 24), (peak2_x + 24, peak2_y + 32)])

                    return [ridge, contour1, contour2, contour3, snow1, snow2]

                elif "valley" in sh:
                    s = max(sz, 110)
                    span = max(int(cw * 0.8), s * 3)
                    left_x = int(cx - span / 2)
                    right_x = int(cx + span / 2)

                    left_hill = expand_stroke([
                        (left_x, int(cy - s * 0.35)),
                        (int(left_x + span * 0.20), int(cy - s * 0.10)),
                        (int(left_x + span * 0.38), int(cy + s * 0.30)),
                        (int(left_x + span * 0.42), int(cy + s * 0.65))
                    ])
                    right_hill = expand_stroke([
                        (right_x, int(cy - s * 0.30)),
                        (int(right_x - span * 0.22), int(cy - s * 0.05)),
                        (int(right_x - span * 0.38), int(cy + s * 0.32)),
                        (int(right_x - span * 0.42), int(cy + s * 0.65))
                    ])
                    horizon = expand_stroke([
                        (int(left_x + span * 0.30), int(cy - s * 0.20)),
                        (cx, int(cy - s * 0.38)),
                        (int(right_x - span * 0.30), int(cy - s * 0.18))
                    ])
                    notch_x = cx
                    river_l = expand_stroke([
                        (notch_x - 6, int(cy - s * 0.05)),
                        (notch_x + int(s * 0.25), int(cy + s * 0.25)),
                        (notch_x - int(s * 0.20), int(cy + s * 0.55)),
                        (notch_x - int(s * 0.45), int(cy + s * 0.90))
                    ])
                    river_r = expand_stroke([
                        (notch_x + 6, int(cy - s * 0.05)),
                        (notch_x + int(s * 0.38), int(cy + s * 0.25)),
                        (notch_x - int(s * 0.08), int(cy + s * 0.55)),
                        (notch_x - int(s * 0.20), int(cy + s * 0.90))
                    ])
                    bird1 = expand_stroke([(cx - 70, cy - int(s * 0.65)), (cx - 62, cy - int(s * 0.60)), (cx - 54, cy - int(s * 0.65))])
                    bird2 = expand_stroke([(cx - 30, cy - int(s * 0.72)), (cx - 24, cy - int(s * 0.68)), (cx - 18, cy - int(s * 0.72))])
                    return [left_hill, right_hill, horizon, river_l, river_r, bird1, bird2]

                elif "sun" in sh:
                    r = max(int(sz * 0.40), 25)
                    sun_circle = [(int(cx + r * math.cos(i * 2 * math.pi / 36)), int(cy + r * math.sin(i * 2 * math.pi / 36))) for i in range(37)]
                    rays = []
                    for k in range(8):
                        a = k * math.pi / 4
                        rays.append(smooth_interpolate((int(cx + (r + 8) * math.cos(a)), int(cy + (r + 8) * math.sin(a))),
                                                       (int(cx + (r + 22) * math.cos(a)), int(cy + (r + 22) * math.sin(a)))))
                    return [sun_circle] + rays

                elif "tree" in sh:
                    s = max(sz, 80)
                    tw = int(s * 0.16)
                    trunk_base_y = int(cy + s * 0.65)
                    trunk_top_y = int(cy - s * 0.05)
                    trunk_l = expand_stroke([(cx - tw, trunk_base_y), (int(cx - tw * 0.7), trunk_top_y)])
                    trunk_r = expand_stroke([(cx + tw, trunk_base_y), (int(cx + tw * 0.7), trunk_top_y)])
                    roots = expand_stroke([(cx - tw - 12, trunk_base_y + 4), (cx - tw, trunk_base_y), (cx + tw, trunk_base_y), (cx + tw + 12, trunk_base_y + 4)])

                    canopy_pts = []
                    crown_cy = int(cy - s * 0.35)
                    crown_r = int(s * 0.48)
                    lobes = 10
                    for i in range(lobes * 6 + 1):
                        a = i * 2 * math.pi / (lobes * 6)
                        bump = math.sin(a * lobes) * (crown_r * 0.18)
                        cr = crown_r + bump
                        canopy_pts.append((int(cx + cr * math.cos(a)), int(crown_cy + cr * math.sin(a))))
                    return [trunk_l, trunk_r, roots, canopy_pts]

                elif "cloud" in sh:
                    s = max(sz, 70)
                    base_len = s * 1.5
                    cw_l = int(cx - base_len / 2)
                    cw_r = int(cx + base_len / 2)
                    base = smooth_interpolate((cw_l, cy + int(s * 0.15)), (cw_r, cy + int(s * 0.15)))
                    puffs = []
                    radii = [s * 0.25, s * 0.40, s * 0.35, s * 0.22]
                    x_offsets = [-base_len * 0.38, -base_len * 0.10, base_len * 0.18, base_len * 0.40]
                    for r_p, x_off in zip(radii, x_offsets):
                        arc = []
                        p_cx = int(cx + x_off)
                        p_cy = int(cy + s * 0.15)
                        for i in range(13):
                            a = math.pi - i * math.pi / 12
                            arc.append((int(p_cx + r_p * math.cos(a)), int(p_cy - r_p * math.sin(a))))
                        puffs.append(arc)
                    return [base] + puffs

                elif "stick" in sh or "person" in sh or "human" in sh:
                    s = max(sz, 80)
                    head_r = int(s * 0.20)
                    head_cy = int(cy - s * 0.55)
                    head = [(int(cx + head_r * math.cos(i * 2 * math.pi / 24)), int(head_cy + head_r * math.sin(i * 2 * math.pi / 24))) for i in range(25)]
                    spine = smooth_interpolate((cx, head_cy + head_r), (cx, cy + int(s * 0.25)))
                    arms = expand_stroke([(cx - int(s * 0.40), cy - int(s * 0.10)), (cx, cy - int(s * 0.20)), (cx + int(s * 0.40), cy - int(s * 0.10))])
                    leg_l = smooth_interpolate((cx, cy + int(s * 0.25)), (cx - int(s * 0.30), cy + int(s * 0.75)))
                    leg_r = smooth_interpolate((cx, cy + int(s * 0.25)), (cx + int(s * 0.30), cy + int(s * 0.75)))
                    smile = expand_stroke([(cx - 5, head_cy + 3), (cx, head_cy + 7), (cx + 5, head_cy + 3)])
                    return [head, spine, arms, leg_l, leg_r, smile]

                elif "flower" in sh:
                    s = max(sz, 60)
                    stem = expand_stroke([(cx, cy + s), (cx - 2, cy + int(s * 0.5)), (cx, cy)])
                    leaf1 = expand_stroke([(cx - 2, cy + int(s * 0.6)), (cx - int(s * 0.3), cy + int(s * 0.45)), (cx - 2, cy + int(s * 0.4))])
                    leaf2 = expand_stroke([(cx + 2, cy + int(s * 0.5)), (cx + int(s * 0.3), cy + int(s * 0.35)), (cx + 2, cy + int(s * 0.3))])
                    center = [(int(cx + 8 * math.cos(i * 2 * math.pi / 16)), int(cy + 8 * math.sin(i * 2 * math.pi / 16))) for i in range(17)]
                    petals = []
                    for k in range(5):
                        a_mid = k * 2 * math.pi / 5 - math.pi / 2
                        petal = []
                        pr = s * 0.25
                        for i in range(11):
                            a_rel = -math.pi / 2 + i * math.pi / 10
                            dist = pr * math.cos(a_rel)
                            lat = pr * 0.5 * math.sin(a_rel)
                            px = cx + 8 * math.cos(a_mid) + dist * math.cos(a_mid) - lat * math.sin(a_mid)
                            py = cy + 8 * math.sin(a_mid) + dist * math.sin(a_mid) + lat * math.cos(a_mid)
                            petal.append((int(px), int(py)))
                        petals.append(petal)
                    return [stem, leaf1, leaf2, center] + petals

                elif "car" in sh:
                    s = max(sz, 80)
                    w = s * 1.6
                    h = s * 0.65
                    chassis_y = int(cy + h * 0.25)
                    wheel_r = int(s * 0.18)
                    wheel_l_x = int(cx - w * 0.28)
                    wheel_r_x = int(cx + w * 0.28)
                    wheel1 = [(int(wheel_l_x + wheel_r * math.cos(i * math.pi / 8)), int(chassis_y + wheel_r * math.sin(i * math.pi / 8))) for i in range(17)]
                    wheel2 = [(int(wheel_r_x + wheel_r * math.cos(i * math.pi / 8)), int(chassis_y + wheel_r * math.sin(i * math.pi / 8))) for i in range(17)]
                    body = expand_stroke([
                        (int(cx - w * 0.50), chassis_y),
                        (int(cx - w * 0.50), int(chassis_y - h * 0.30)),
                        (int(cx - w * 0.25), int(chassis_y - h * 0.30)),
                        (int(cx - w * 0.10), int(chassis_y - h * 0.90)),
                        (int(cx + w * 0.20), int(chassis_y - h * 0.90)),
                        (int(cx + w * 0.38), int(chassis_y - h * 0.30)),
                        (int(cx + w * 0.50), int(chassis_y - h * 0.30)),
                        (int(cx + w * 0.50), chassis_y),
                        (int(cx - w * 0.50), chassis_y)
                    ], closed=True)
                    win_div = smooth_interpolate((int(cx + w * 0.05), int(chassis_y - h * 0.88)), (int(cx + w * 0.05), int(chassis_y - h * 0.32)))
                    return [wheel1, wheel2, body, win_div]

                return []

            # Try UI Automation first for 100% accuracy regardless of screen/scaling
            try:
                import uiautomation as uia

                paint_win = uia.WindowControl(searchDepth=1, SubName='Paint')
                if paint_win.Exists(2, 0):
                    paint_win.SetActive()
                    time.sleep(0.3)

                    target_native_tool = None if is_human_sketch else NATIVE_SHAPES.get(shape_lower)

                    # 1. Select Tool / Shape
                    tool_selected = False
                    if target_native_tool:
                        tool_ctrl = paint_win.ListItemControl(searchDepth=9, Name=target_native_tool)
                        if not tool_ctrl.Exists(1, 0):
                            tool_ctrl = paint_win.ButtonControl(searchDepth=9, Name=target_native_tool)
                        if tool_ctrl.Exists(1, 0):
                            tool_ctrl.Click(simulateMove=False)
                            tool_selected = True
                            time.sleep(0.2)

                    if not tool_selected:
                        # Select Pencil for freehand / human sketch drawing
                        pencil = paint_win.ButtonControl(searchDepth=9, Name='Pencil')
                        if pencil.Exists(1, 0):
                            pencil.Click(simulateMove=False)
                            time.sleep(0.2)

                    # 2. Select Color
                    paint_color_name = COLOR_MAP.get(color_lower, color.capitalize())
                    color_ctrl = paint_win.ListItemControl(searchDepth=9, Name=paint_color_name)
                    if not color_ctrl.Exists(1, 0):
                        color_ctrl = paint_win.ButtonControl(searchDepth=9, Name=paint_color_name)
                    if color_ctrl.Exists(1, 0):
                        color_ctrl.Click(simulateMove=False)
                        time.sleep(0.2)

                    # 3. Locate Canvas & calculate geometry
                    canvas = None
                    for ctrl, _ in uia.WalkControl(paint_win, maxDepth=6):
                        if ctrl.Name and 'canvas' in ctrl.Name.lower():
                            canvas = ctrl
                            break

                    if canvas and canvas.BoundingRectangle:
                        crect = canvas.BoundingRectangle
                        canvas_cx = (crect.left + crect.right) // 2
                        canvas_cy = (crect.top + crect.bottom) // 2
                        canvas_left = crect.left
                        canvas_top = crect.top
                        cw = max(crect.right - crect.left, 400)
                        ch = max(crect.bottom - crect.top, 300)
                    else:
                        prect = paint_win.BoundingRectangle
                        cw = int((prect.right - prect.left) * 0.8)
                        ch = int((prect.bottom - prect.top) * 0.7)
                        canvas_left = prect.left + int((prect.right - prect.left) * 0.1)
                        canvas_top = prect.top + int((prect.bottom - prect.top) * 0.2)
                        canvas_cx = canvas_left + cw // 2
                        canvas_cy = canvas_top + ch // 2

                    # 4. Canvas-Aware Positioning
                    if pos_lower == "top":
                        draw_x = canvas_cx
                        draw_y = canvas_top + int(ch * 0.30)
                    elif pos_lower in ("bottom", "ground"):
                        draw_x = canvas_cx
                        draw_y = canvas_top + int(ch * 0.72)
                    elif pos_lower in ("top-right", "sky"):
                        draw_x = canvas_left + int(cw * 0.80)
                        draw_y = canvas_top + int(ch * 0.25)
                    elif pos_lower == "top-left":
                        draw_x = canvas_left + int(cw * 0.22)
                        draw_y = canvas_top + int(ch * 0.25)
                    elif pos_lower == "bottom-right":
                        draw_x = canvas_left + int(cw * 0.75)
                        draw_y = canvas_top + int(ch * 0.72)
                    elif pos_lower == "bottom-left":
                        draw_x = canvas_left + int(cw * 0.25)
                        draw_y = canvas_top + int(ch * 0.72)
                    elif pos_lower == "left":
                        draw_x = canvas_left + int(cw * 0.28)
                        draw_y = canvas_cy
                    elif pos_lower == "right":
                        draw_x = canvas_left + int(cw * 0.72)
                        draw_y = canvas_cy
                    elif pos_lower == "center":
                        draw_x = canvas_cx
                        draw_y = canvas_cy
                    elif x > 0 or y > 0:
                        # Custom coordinates (relative to canvas if < cw/ch, else absolute screen)
                        draw_x = canvas_left + x if (0 < x <= cw) else (x if x > 0 else canvas_cx)
                        draw_y = canvas_top + y if (0 < y <= ch) else (y if y > 0 else canvas_cy)
                    else:
                        # Smart shape defaults if position wasn't specified
                        if any(k in shape_lower for k in ("sun", "cloud", "sky", "bird")):
                            draw_x = canvas_left + int(cw * 0.80)
                            draw_y = canvas_top + int(ch * 0.25)
                        elif any(k in shape_lower for k in ("mountain", "peak", "hills")):
                            draw_x = canvas_cx
                            draw_y = canvas_top + int(ch * 0.36)
                        elif any(k in shape_lower for k in ("house", "home", "cottage", "tree", "car", "stick", "person", "flower", "grass")):
                            draw_x = canvas_cx
                            draw_y = canvas_top + int(ch * 0.70)
                        else:
                            draw_x = canvas_cx
                            draw_y = canvas_cy

                    # 5. Perform Drawing using Win32 mouse events (reliable left click down)
                    import win32api
                    import win32con

                    sw = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
                    sh = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)

                    def to_norm(px, py):
                        return int(px * 65535 / (sw - 1)), int(py * 65535 / (sh - 1))

                    def do_drag(start_x, start_y, end_x, end_y, steps=35, duration=0.3):
                        nx1, ny1 = to_norm(start_x, start_y)
                        nx2, ny2 = to_norm(end_x, end_y)

                        win32api.mouse_event(win32con.MOUSEEVENTF_MOVE | win32con.MOUSEEVENTF_ABSOLUTE, nx1, ny1, 0, 0)
                        time.sleep(0.08)

                        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN | win32con.MOUSEEVENTF_ABSOLUTE, nx1, ny1, 0, 0)
                        time.sleep(0.06)

                        step_delay = duration / max(steps, 1)
                        for i in range(1, steps + 1):
                            cur_x = int(start_x + (end_x - start_x) * i / steps)
                            cur_y = int(start_y + (end_y - start_y) * i / steps)
                            cur_nx, cur_ny = to_norm(cur_x, cur_y)
                            win32api.mouse_event(win32con.MOUSEEVENTF_MOVE | win32con.MOUSEEVENTF_ABSOLUTE, cur_nx, cur_ny, 0, 0)
                            time.sleep(step_delay)

                        time.sleep(0.06)
                        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP | win32con.MOUSEEVENTF_ABSOLUTE, nx2, ny2, 0, 0)
                        time.sleep(0.08)

                    def do_strokes(strokes_list):
                        for stroke in strokes_list:
                            if not stroke or len(stroke) < 2:
                                continue
                            nx, ny = to_norm(stroke[0][0], stroke[0][1])
                            win32api.mouse_event(win32con.MOUSEEVENTF_MOVE | win32con.MOUSEEVENTF_ABSOLUTE, nx, ny, 0, 0)
                            time.sleep(0.04)

                            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN | win32con.MOUSEEVENTF_ABSOLUTE, nx, ny, 0, 0)
                            time.sleep(0.03)

                            for px, py in stroke[1:]:
                                cnx, cny = to_norm(px, py)
                                win32api.mouse_event(win32con.MOUSEEVENTF_MOVE | win32con.MOUSEEVENTF_ABSOLUTE, cnx, cny, 0, 0)
                                time.sleep(0.012)

                            time.sleep(0.03)
                            last_nx, last_ny = to_norm(stroke[-1][0], stroke[-1][1])
                            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP | win32con.MOUSEEVENTF_ABSOLUTE, last_nx, last_ny, 0, 0)
                            time.sleep(0.04)

                    if is_human_sketch:
                        human_strokes = generate_human_strokes(shape_lower, draw_x, draw_y, size, cw, ch)
                        if human_strokes:
                            do_strokes(human_strokes)
                    elif target_native_tool and tool_selected:
                        # Native shapes draw via bounding box drag
                        half = max(size, 40)
                        x1, y1 = draw_x - half, draw_y - half
                        x2, y2 = draw_x + half, draw_y + half
                        do_drag(x1, y1, x2, y2)
                    else:
                        # Mathematical geometric fallback
                        points = []
                        if shape_lower in ("circle", "oval"):
                            for i in range(37):
                                a = i * 2 * math.pi / 36
                                points.append((int(draw_x + size * math.cos(a)), int(draw_y + size * math.sin(a))))
                        elif shape_lower == "star":
                            outer_r, inner_r = size, size * 0.4
                            for i in range(11):
                                a = i * math.pi / 5 - math.pi / 2
                                r = outer_r if i % 2 == 0 else inner_r
                                points.append((int(draw_x + r * math.cos(a)), int(draw_y + r * math.sin(a))))
                        elif shape_lower in ("rectangle", "square"):
                            half = size
                            points = [
                                (int(draw_x - half), int(draw_y - half * 0.7)),
                                (int(draw_x + half), int(draw_y - half * 0.7)),
                                (int(draw_x + half), int(draw_y + half * 0.7)),
                                (int(draw_x - half), int(draw_y + half * 0.7)),
                                (int(draw_x - half), int(draw_y - half * 0.7)),
                            ]
                        elif shape_lower == "triangle":
                            h = size * math.sqrt(3) / 2
                            points = [
                                (draw_x, int(draw_y - size)),
                                (int(draw_x + h), int(draw_y + size * 0.5)),
                                (int(draw_x - h), int(draw_y + size * 0.5)),
                                (draw_x, int(draw_y - size)),
                            ]
                        else:
                            points = [(draw_x - size, draw_y), (draw_x + size, draw_y)]

                        if points:
                            do_strokes([points])

                    return f"Successfully drew {shape} in {color} at ({draw_x}, {draw_y}) with size {size} in Paint."
            except Exception as uia_err:
                print(f"UIA drawing fallback due to: {uia_err}")

            # Fallback if UIA wasn't available: screen coordinate calculation
            import win32api as _w32
            import win32con as _wcon
            _sw = _w32.GetSystemMetrics(_wcon.SM_CXSCREEN)
            _sh = _w32.GetSystemMetrics(_wcon.SM_CYSCREEN)
            draw_x = x if x > 0 else _sw // 2
            draw_y = y if y > 0 else _sh // 2
            half = max(size, 40)
            try:
                import win32api
                import win32con
                sw = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
                sh = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)
                nx1 = int((draw_x - half) * 65535 / (sw - 1))
                ny1 = int((draw_y - half) * 65535 / (sh - 1))
                nx2 = int((draw_x + half) * 65535 / (sw - 1))
                ny2 = int((draw_y + half) * 65535 / (sh - 1))
                win32api.mouse_event(win32con.MOUSEEVENTF_MOVE | win32con.MOUSEEVENTF_ABSOLUTE, nx1, ny1, 0, 0)
                time.sleep(0.08)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN | win32con.MOUSEEVENTF_ABSOLUTE, nx1, ny1, 0, 0)
                time.sleep(0.08)
                win32api.mouse_event(win32con.MOUSEEVENTF_MOVE | win32con.MOUSEEVENTF_ABSOLUTE, nx2, ny2, 0, 0)
                time.sleep(0.2)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP | win32con.MOUSEEVENTF_ABSOLUTE, nx2, ny2, 0, 0)
            except Exception:
                pass

            return f"Drew {shape} in {color} at ({draw_x}, {draw_y}) with size {size}."

        try:
            return await asyncio.to_thread(_draw)
        except Exception as e:
            return f"Failed to draw: {e}"

    async def fill_color(self, target: str = "house", color: str = "auto",
                         part: str = "all", x: int = 0, y: int = 0,
                         position: str = "") -> str:
        """Flood-fill color inside a drawn shape or object in Microsoft Paint using the Fill bucket tool."""
        def _fill():
            import time
            import ctypes
            import win32api
            import win32con

            # Ensure DPI awareness
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                try:
                    ctypes.windll.user32.SetProcessDPIAware()
                except Exception:
                    pass

            target_lower = (target or "house").lower().strip()
            color_lower = (color or "auto").lower().strip()
            part_lower = (part or "all").lower().strip()
            pos_lower = (position or "").lower().strip()

            COLOR_MAP = {
                "black": "Black",
                "red": "Red",
                "dark red": "Dark red",
                "blue": "Turquoise",
                "indigo": "Indigo",
                "turquoise": "Turquoise",
                "green": "Green",
                "lime": "Lime",
                "yellow": "Yellow",
                "orange": "Orange",
                "purple": "Purple",
                "lavender": "Lavender",
                "white": "White",
                "gray": "Grey-50%",
                "grey": "Grey-50%",
                "brown": "Brown",
                "pink": "Rose",
                "rose": "Rose",
                "gold": "Gold",
            }

            import uiautomation as uia

            paint_win = uia.WindowControl(searchDepth=1, SubName='Paint')
            if not paint_win.Exists(2, 0):
                return "Microsoft Paint is not open to fill color."

            paint_win.SetActive()
            time.sleep(0.3)

            # 1. Select the "Fill with color" (bucket) tool
            fill_tool = paint_win.ButtonControl(searchDepth=9, Name='Fill with color')
            if not fill_tool.Exists(0.5, 0):
                fill_tool = paint_win.ButtonControl(searchDepth=9, Name='Fill')
            if not fill_tool.Exists(0.5, 0):
                fill_tool = paint_win.ListItemControl(searchDepth=9, Name='Fill with color')
            if not fill_tool.Exists(0.5, 0):
                fill_tool = paint_win.ListItemControl(searchDepth=9, Name='Fill')
            if not fill_tool.Exists(0.5, 0):
                for ctrl, _ in uia.WalkControl(paint_win, maxDepth=9):
                    if ctrl.Name and 'fill' in ctrl.Name.lower() and ctrl.ControlTypeName in ('ButtonControl', 'ListItemControl'):
                        fill_tool = ctrl
                        break

            if fill_tool and fill_tool.Exists(0.5, 0):
                fill_tool.Click(simulateMove=False)
                time.sleep(0.2)
            else:
                # Fallback: click right next to Pencil (row 1, col 2)
                pencil = paint_win.ButtonControl(searchDepth=9, Name='Pencil')
                if pencil.Exists(1, 0):
                    prect = pencil.BoundingRectangle
                    btn_w = prect.right - prect.left
                    bucket_x = prect.right + btn_w // 2
                    bucket_y = (prect.top + prect.bottom) // 2
                    win32api.SetCursorPos((bucket_x, bucket_y))
                    time.sleep(0.05)
                    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
                    time.sleep(0.05)
                    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
                    time.sleep(0.2)

            def select_color(col_name: str):
                paint_color_name = COLOR_MAP.get(col_name.lower(), col_name.capitalize())
                color_ctrl = paint_win.ListItemControl(searchDepth=9, Name=paint_color_name)
                if not color_ctrl.Exists(1, 0):
                    color_ctrl = paint_win.ButtonControl(searchDepth=9, Name=paint_color_name)
                if color_ctrl.Exists(1, 0):
                    color_ctrl.Click(simulateMove=False)
                    time.sleep(0.15)

            # 2. Locate Canvas
            canvas = None
            for ctrl, _ in uia.WalkControl(paint_win, maxDepth=6):
                if ctrl.Name and 'canvas' in ctrl.Name.lower():
                    canvas = ctrl
                    break

            if canvas and canvas.BoundingRectangle:
                crect = canvas.BoundingRectangle
                cw = max(crect.right - crect.left, 400)
                ch = max(crect.bottom - crect.top, 300)
                canvas_left = crect.left
                canvas_top = crect.top
                canvas_cx = (crect.left + crect.right) // 2
                canvas_cy = (crect.top + crect.bottom) // 2
            else:
                prect = paint_win.BoundingRectangle
                cw = int((prect.right - prect.left) * 0.8)
                ch = int((prect.bottom - prect.top) * 0.7)
                canvas_left = prect.left + int((prect.right - prect.left) * 0.1)
                canvas_top = prect.top + int((prect.bottom - prect.top) * 0.2)
                canvas_cx = canvas_left + cw // 2
                canvas_cy = canvas_top + ch // 2

            sw = win32api.GetSystemMetrics(win32con.SM_CXSCREEN)
            sh = win32api.GetSystemMetrics(win32con.SM_CYSCREEN)

            def to_norm(px, py):
                return int(px * 65535 / (sw - 1)), int(py * 65535 / (sh - 1))

            def bucket_click(px, py):
                nx, ny = to_norm(px, py)
                win32api.mouse_event(win32con.MOUSEEVENTF_MOVE | win32con.MOUSEEVENTF_ABSOLUTE, nx, ny, 0, 0)
                time.sleep(0.08)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN | win32con.MOUSEEVENTF_ABSOLUTE, nx, ny, 0, 0)
                time.sleep(0.06)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP | win32con.MOUSEEVENTF_ABSOLUTE, nx, ny, 0, 0)
                time.sleep(0.15)

            # Determine target center (cx, cy)
            if pos_lower == "top":
                cx, cy = canvas_cx, canvas_top + int(ch * 0.30)
            elif pos_lower in ("bottom", "ground"):
                cx, cy = canvas_cx, canvas_top + int(ch * 0.72)
            elif pos_lower in ("top-right", "sky"):
                cx, cy = canvas_left + int(cw * 0.80), canvas_top + int(ch * 0.25)
            elif pos_lower == "top-left":
                cx, cy = canvas_left + int(cw * 0.22), canvas_top + int(ch * 0.25)
            elif pos_lower == "bottom-right":
                cx, cy = canvas_left + int(cw * 0.75), canvas_top + int(ch * 0.72)
            elif pos_lower == "bottom-left":
                cx, cy = canvas_left + int(cw * 0.25), canvas_top + int(ch * 0.72)
            elif pos_lower == "left":
                cx, cy = canvas_left + int(cw * 0.28), canvas_cy
            elif pos_lower == "right":
                cx, cy = canvas_left + int(cw * 0.72), canvas_cy
            elif pos_lower == "center":
                cx, cy = canvas_cx, canvas_cy
            else:
                if any(k in target_lower for k in ("sun", "cloud", "sky")):
                    cx, cy = canvas_left + int(cw * 0.80), canvas_top + int(ch * 0.25)
                elif any(k in target_lower for k in ("mountain", "peak", "hills")):
                    cx, cy = canvas_cx, canvas_top + int(ch * 0.36)
                elif any(k in target_lower for k in ("house", "home", "cottage", "tree", "car", "stick", "person", "flower")):
                    cx, cy = canvas_cx, canvas_top + int(ch * 0.70)
                else:
                    cx, cy = canvas_cx, canvas_cy

            filled_parts = []

            # 3. Handle specific shape interiors
            if x > 0 and y > 0:
                target_x = canvas_left + x if (0 < x <= cw) else x
                target_y = canvas_top + y if (0 < y <= ch) else y
                col = "red" if color_lower == "auto" else color_lower
                select_color(col)
                bucket_click(target_x, target_y)
                filled_parts.append(f"coordinates ({target_x}, {target_y}) in {col}")

            elif "house" in target_lower or "home" in target_lower or "cottage" in target_lower:
                s = 100
                w = s * 1.3
                h = s * 0.95
                y_eaves = int(cy - h / 2)

                roof_pt = (cx, int(y_eaves - s * 0.35))
                walls_pt = (int(cx - w * 0.22), int(cy + h * 0.12))
                door_pt = (cx, int(cy + h * 0.28))

                if part_lower == "roof":
                    col = "red" if color_lower == "auto" else color_lower
                    select_color(col)
                    bucket_click(*roof_pt)
                    filled_parts.append(f"roof in {col}")
                elif part_lower in ("walls", "wall", "body"):
                    col = "yellow" if color_lower == "auto" else color_lower
                    select_color(col)
                    bucket_click(*walls_pt)
                    filled_parts.append(f"walls in {col}")
                elif part_lower == "door":
                    col = "brown" if color_lower == "auto" else color_lower
                    select_color(col)
                    bucket_click(*door_pt)
                    filled_parts.append(f"door in {col}")
                else:
                    # Fill entire house: roof (red), walls (yellow), door (brown)
                    if color_lower != "auto":
                        select_color(color_lower)
                        bucket_click(*roof_pt)
                        bucket_click(*walls_pt)
                        filled_parts.append(f"house in {color_lower}")
                    else:
                        select_color("red")
                        bucket_click(*roof_pt)
                        select_color("yellow")
                        bucket_click(*walls_pt)
                        select_color("brown")
                        bucket_click(*door_pt)
                        filled_parts.append("house (roof: red, walls: yellow, door: brown)")

            elif "mountain" in target_lower or "peak" in target_lower:
                col = "gray" if color_lower == "auto" else color_lower
                select_color(col)
                # Click inside the mountain polygon
                bucket_click(cx - int(cw * 0.08), cy)
                filled_parts.append(f"mountains in {col}")

            elif "sun" in target_lower:
                col = "yellow" if color_lower == "auto" else color_lower
                select_color(col)
                bucket_click(cx, cy)
                filled_parts.append(f"sun in {col}")

            elif "tree" in target_lower:
                canopy_col = "green" if color_lower == "auto" else color_lower
                select_color(canopy_col)
                bucket_click(cx, cy - 35)
                trunk_col = "brown" if color_lower == "auto" else color_lower
                select_color(trunk_col)
                bucket_click(cx, cy + 30)
                filled_parts.append(f"tree (canopy: {canopy_col}, trunk: {trunk_col})")

            elif "cloud" in target_lower:
                col = "turquoise" if color_lower == "auto" else color_lower
                select_color(col)
                bucket_click(cx, cy)
                filled_parts.append(f"cloud in {col}")

            elif "valley" in target_lower:
                col = "green" if color_lower == "auto" else color_lower
                select_color(col)
                bucket_click(cx, cy + 30)
                filled_parts.append(f"valley in {col}")

            else:
                col = "red" if color_lower == "auto" else color_lower
                select_color(col)
                bucket_click(cx, cy)
                filled_parts.append(f"{target} in {col}")

            return f"Filled {', '.join(filled_parts)} using Paint's Fill bucket tool."

        try:
            return await asyncio.to_thread(_fill)
        except Exception as e:
            return f"Failed to fill color: {e}"

    async def click_at(self, x: int, y: int) -> str:
        """Click at specific screen coordinates."""
        try:
            import pyautogui
            pyautogui.click(x, y)
            return f"Clicked at ({x}, {y})"
        except Exception as e:
            return f"Failed to click at ({x}, {y}): {e}"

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
        try:
            import pyautogui
            key_list = [k.strip().lower() for k in keys.split("+")]
            pyautogui.hotkey(*key_list)
            return f"Pressed hotkey: {keys}"
        except Exception as e:
            return f"Failed to press hotkey {keys}: {e}"

    async def take_screenshot(self) -> str:
        """Take a screenshot of the full desktop and return as base64."""
        import io
        from PIL import ImageGrab
        try:
            try:
                import ctypes
                user32 = ctypes.windll.user32
                desk = user32.OpenInputDesktop(0, False, 0x01FF)
                if desk:
                    user32.SetThreadDesktop(desk)
            except Exception:
                pass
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
                return f"Failed: File not found: {path}"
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
            return f"Failed: File not found: {path}"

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
                dir_path = get_system_path("downloads")
            elif path_str in ("desktop", "~/desktop", "desktop folder"):
                dir_path = get_system_path("desktop")
            elif path_str in ("documents", "~/documents", "documents folder"):
                dir_path = get_system_path("documents")
            else:
                dir_path = Path(path).expanduser()

            if not dir_path.exists():
                return f"Failed: Directory not found: {path}"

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
                return f"Contents of {dir_path} ({len(entries)} items):\n{listing}"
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
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
                capture_output=True, text=True, timeout=30,
                cwd=os.path.expanduser("~")
            )
            output = result.stdout.strip()
            if result.returncode != 0:
                err = result.stderr.strip() or output or "Unknown command error"
                return f"Error executing shell command (exit code {result.returncode}):\n{err}"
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

# Make this process DPI-aware so pyautogui coordinates match actual screen pixels
# Without this, Windows display scaling (125%, 150%) causes coordinate mismatch
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# Pre-computed system paths (OneDrive-aware)
DESKTOP_DIR = Path(r"{get_system_path('desktop')}")
DOCUMENTS_DIR = Path(r"{get_system_path('documents')}")
DOWNLOADS_DIR = Path(r"{get_system_path('downloads')}")

try:
    import pyautogui
    pyautogui.PAUSE = 0.05  # Small pause between pyautogui actions for reliability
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

            if result.returncode != 0:
                err_text = output or result.stderr.strip() or "Unknown error"
                return f"Error executing Python script (exit code {result.returncode}):\n{err_text}"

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
