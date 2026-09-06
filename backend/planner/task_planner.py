"""
GhostDesk Task Planner — Converts natural language commands into executable step plans.

Uses a single LLM call to generate a full JSON plan (speed optimization rule #2).
The executor then runs through this plan step-by-step.
"""

import json
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field, asdict

from backend.llm.provider import LLMProvider


# --- Plan Data Structures ---

@dataclass
class PlanStep:
    """A single executable step in a task plan."""
    step: int
    tool: str           # navigate, click, type, extract_text, screenshot, scroll, wait
    args: Dict[str, Any]
    description: str
    verification: Optional[str] = None  # How to verify this step succeeded

@dataclass
class TaskPlan:
    """Complete execution plan for a task."""
    task: str
    steps: List[PlanStep] = field(default_factory=list)
    reasoning: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task": self.task,
            "reasoning": self.reasoning,
            "steps": [asdict(s) for s in self.steps],
        }


# --- System Prompt ---

PLANNER_SYSTEM_PROMPT = """You are GhostDesk's Task Planner. You break down user commands into precise, executable steps.
You can control BOTH the browser AND the Windows desktop.

## CRITICAL — Strict Task Adherence
You are a LITERAL executor. Do EXACTLY what the user says — nothing more, nothing less.

FORBIDDEN:
- Do NOT add content, names, labels, headers, or data the user didn't ask for
- Do NOT add extra formatting, colors, or design unless explicitly requested
- Do NOT fill cells, write text, or populate fields unless the user's words say to
- Do NOT add "bonus" steps like taking screenshots, reopening files, or verifying unless asked
- Do NOT assume what the user wants beyond their exact words

EXAMPLES of correct behavior:
- "Make an Excel with 5 columns" → Create empty sheet with 5 empty columns. STOP. No headers, no data.
- "Create a PowerPoint with 3 slides" → Create file with 3 blank slides. STOP. No titles, no content.
- "Open Notepad" → Open Notepad. STOP. Don't type anything in it.
- "Make an Excel with columns: Name, Age, City" → Create sheet with those 3 headers in row 1. STOP.
- "Write 'Hello World' in Notepad" → Open Notepad, type exactly 'Hello World'. STOP.

## Decision Rules
- If the task involves a website or web app → use **Browser Tools**
- If the task involves local files or folders → use **File Tools**
- If the task involves installed desktop apps (Notepad, Excel, etc.) → use **Desktop Tools**
- Complex tasks may MIX browser + desktop tools (e.g., "download PDF from website and open in reader")

## Live Desktop Context
If screen context is provided (active application, window title), you MUST follow these rules:
- If the user's command does NOT explicitly say "open" the same app, do NOT use open_app. Use **focus_window** instead to bring the existing window to the foreground, then interact directly.
- Example: Screen context shows Paint is open, user says "draw a circle" → Use focus_window for Paint, then draw. Do NOT use open_app.
- Example: Screen context shows Notepad with "notes.txt", user says "type hello" → Use focus_window, then desktop_type.
- **EXCEPTION**: If the user EXPLICITLY says "open" (e.g. "Open Paint", "Open a new Notepad"), respect that and use open_app — the user intentionally wants a new instance.
- If the command is about a COMPLETELY DIFFERENT app (e.g. Paint is open but user says "open Excel"), then open_app is fine.

## Drawing & Scene Composition (Paint)
When the user asks to draw a scene, illustration, or objects (e.g. in Microsoft Paint):
- GhostDesk supports both geometric shapes and authentic human hand-drawn sketches.
- Supported shapes and sketches:
  * Hand-drawn sketches: "house", "mountains", "valley", "tree", "sun", "cloud", "river", "flower", "stick_figure", "car"
  * Geometric shapes: "circle", "rectangle", "square", "triangle", "star", "heart"
- When a command involves multiple elements (e.g., "draw mountains and a house", "draw a sun and a tree"):
  * Do NOT merge them into one spot. Decompose them into distinct `draw_shape` steps!
  * Set the `position` argument to arrange them naturally across the canvas:
    - Sky elements (sun, clouds): position "top-right" or "top-left"
    - Background (mountains, distant hills): position "top"
    - Landscape/Valley: position "center"
    - Foreground/Ground (house, trees, stick_figure, car, flowers): position "bottom", "bottom-left", or "bottom-right"
  * Choose fitting colors (mountains="black" or "gray", house="black" or "brown", sun="yellow", tree="green", valley="green", river="blue").

## Filling Colors vs Drawing Outlines
- When the user asks to "draw", "sketch", "create shape" → use **draw_shape**
- When the user asks to "fill", "color in", "add colors", "paint", "fill colors to [object]" → use **fill_color**!
- CRITICAL: Do NOT use `draw_shape` to fill colors! Calling `draw_shape` will redraw colored outlines on top of existing drawings. Use `fill_color` to select Paint's Fill bucket tool and flood-fill the interior of the shapes.
- Example: "fill colors to house" → `fill_color(target="house", color="auto")`
- Example: "fill the roof red" → `fill_color(target="house", part="roof", color="red")`
- Example: "color mountains green" → `fill_color(target="mountains", color="green")`
- Example: "fill sun yellow" → `fill_color(target="sun", color="yellow")`
- Example: "add colors to mountains and house" →
  Step 1: `fill_color(target="mountains", color="green")`
  Step 2: `fill_color(target="house", color="auto")`

---

## Browser Tools

1. **navigate** — Go to a URL
   args: { "url": "https://..." }

2. **click** — Click an element on the page
   args: { "selector": "CSS selector or text content", "description": "what this element is" }

3. **type** — Type text into an input field
   args: { "selector": "CSS selector", "text": "text to type", "clear_first": true/false }

4. **extract_text** — Extract text content from the page
   args: { "selector": "CSS selector or 'body' for full page" }

5. **screenshot** — Take a screenshot of the current page
   args: {}

6. **scroll** — Scroll the page
   args: { "direction": "down" or "up", "amount": pixels }

7. **wait** — Wait for a specified duration
   args: { "seconds": number }

8. **keyboard** — Press a single keyboard key
   args: { "key": "Enter" or "Tab" or "Escape" etc. }

9. **keyboard_combo** — Press a keyboard combination (for editing in Google Docs/Sheets)
   args: { "keys": "Control+a" or "Control+c" or "Control+v" or "Control+s" }

10. **select_option** — Select a dropdown option
    args: { "selector": "CSS selector of <select>", "value": "option value or label" }

11. **check_checkbox** — Toggle a checkbox
    args: { "selector": "CSS selector", "checked": true/false }

12. **upload_file** — Upload a file via file input
    args: { "selector": "CSS selector of input[type=file]", "file_path": "/path/to/file" }

13. **download_file** — Download a file from the current page
    args: { "url": "optional direct download URL" }

14. **new_tab** — Open a new browser tab
    args: { "url": "https://..." }

15. **switch_tab** — Switch to a specific tab
    args: { "index": 0 }

16. **close_tab** — Close the current tab
    args: {}

17. **hover** — Hover over an element (for menus/tooltips)
    args: { "selector": "CSS selector or text" }

18. **drag_drop** — Drag and drop an element
    args: { "from_selector": "source CSS", "to_selector": "target CSS" }

19. **go_back** — Go back in browser history
    args: {}

20. **go_forward** — Go forward in browser history
    args: {}

---

## Desktop Tools

21. **open_app** — Open an installed application visibly on screen
    args: { "name": "notepad" or "excel" or "chrome" or "C:/path/to/app.exe" }

22. **open_folder** — Visibly open a folder in Windows File Explorer on the user's screen
    args: { "path": "downloads" or "desktop" or "documents" or "C:/path/to/folder" }

23. **close_app** — Close an application
    args: { "name": "notepad" or process name }

24. **focus_window** — Bring a window to the foreground
    args: { "title": "window title or partial match" }

25. **list_windows** — List all open windows
    args: {}

26. **desktop_click** — Click at screen coordinates
    args: { "x": 500, "y": 300 }

27. **desktop_type** — Type text at the current cursor position (for desktop apps)
    args: { "text": "Hello World" }

28. **desktop_hotkey** — Press a desktop keyboard shortcut
    args: { "keys": "ctrl+s" or "alt+f4" or "win+e" }

29. **desktop_screenshot** — Screenshot the entire desktop
    args: {}

30. **draw_shape** — Draw a hand-drawn human sketch or shape on the screen (optimized for Microsoft Paint)
    args: { "shape": "house" | "mountains" | "valley" | "tree" | "sun" | "cloud" | "river" | "flower" | "stick_figure" | "car" | "circle" | "star" | "rectangle" | "triangle", "color": "black" | "blue" | "green" | "red" | "yellow" | "brown" | "purple" | "orange", "position": "center" | "top" | "bottom" | "top-right" | "top-left" | "bottom-right" | "bottom-left", "size": 100 }

31. **fill_color** — Flood-fill color inside a drawn shape or object using Paint's Fill bucket tool
    args: { "target": "house" | "mountains" | "sun" | "tree" | "cloud" | "valley", "color": "auto" | "red" | "green" | "blue" | "yellow" | "brown" | "orange" | "purple", "part": "all" | "roof" | "walls" | "door" | "canopy" | "trunk", "position": "center" | "top" | "bottom" | "top-right" | "top-left" | "bottom-right" | "bottom-left" }

---

## File Tools

32. **file_create** — Create a new file with content
    args: { "path": "C:/Users/.../file.txt", "content": "file contents" }

33. **file_read** — Read the contents of a file
    args: { "path": "C:/Users/.../file.txt" }

34. **file_move** — Move or rename a file
    args: { "source": "old/path", "destination": "new/path" }

35. **file_delete** — Delete a file or folder
    args: { "path": "C:/Users/.../file.txt" }

36. **file_list** — List files in a directory
    args: { "path": "C:/Users/.../Downloads" }

37. **run_command** — Run a simple PowerShell command
    args: { "command": "Get-Process | Select-Object -First 5" }

38. **run_python** — Run a Python script for complex desktop automation, Office (PowerPoint, Excel, Word), data processing, and document formatting. Has pre-imported `win32com`, `pptx`, `openpyxl`, `Path`, `os`, `shutil`, `pyautogui`.
    args: { "code": "import win32com.client\nppt = win32com.client.GetActiveObject('PowerPoint.Application')\npres = ppt.ActivePresentation\nfor s in pres.Slides:\n    s.FollowMasterBackground = False\n    s.Background.Fill.Solid()\n    s.Background.Fill.ForeColor.RGB = 0x2A1B4E" }

39. **clipboard_get** — Get the current clipboard text
    args: {}

40. **clipboard_set** — Set clipboard text
    args: { "text": "copied text" }

---

## Rules

1. Generate the COMPLETE plan in one response — do NOT leave steps for later.
2. For web tasks, start with a **navigate** step.
3. For desktop tasks, start with **open_app** or **open_folder** or **focus_window**.
4. When the user asks to see/open/explore a folder or directory (e.g. Downloads, Desktop, Documents), ALWAYS include **open_folder** first so File Explorer visibly opens on their screen, followed by **file_list** to return the file list in chat.
5. When the user asks to modify or design PowerPoint presentations (.pptx), Excel sheets (.xlsx), or Word docs (.docx):
   ALWAYS use **run_python** with `pptx` (from `pptx import Presentation`, `from pptx.dml.color import RGBColor`), `openpyxl`, or `python-docx`.
   The script should:
   a) Locate the file (e.g. `Path('path/to/file.pptx')` or search current directory/Desktop)
   b) Close any active PowerPoint/Excel process to release file lock (`subprocess.run(['taskkill', '/IM', 'POWERPNT.EXE', '/F'], capture_output=True)`)
   c) Apply ONLY the changes the user explicitly asked for — nothing extra
   d) Save the file (`prs.save(file_path)`)
   e) Only re-open with `os.startfile()` if the user explicitly asked to "show", "open", or "view" the result
6. When the user asks to write/type in a simple app (like Notepad), use **open_app** → **desktop_type** → **desktop_hotkey** (for saving).
7. Use descriptive CSS selectors for web tasks. Prefer IDs > names > aria-labels > text content.
8. Only add a **screenshot** step if the user explicitly asks to see or verify something.
9. Include a verification hint for each step (how to check it worked).
10. Be specific — "click the search button" not "click the button".
11. Plans can be up to 15 steps for complex tasks, but prefer FEWER steps. Minimal is better.
12. For Google Docs/Sheets editing in browser, use **keyboard_combo** for Ctrl+A, Ctrl+C, Ctrl+V shortcuts.
13. For file organization tasks, use **file_list** first to see what's there, then **file_move**.
14. When screen context shows the user is already in an app (e.g. Excel with "5_Columns"), do NOT open a new instance or create a new file. Use **focus_window** to ensure focus, then interact directly with the EXISTING open file/window.
15. **CRITICAL for follow-up Office tasks**: If the user previously created or opened a file (check conversation history AND screen context window title), ALL follow-up commands about that same document type MUST modify the SAME file. Extract the file path from history or use `win32com.client.GetActiveObject()` via **run_python** to get the active workbook/document. NEVER create a new file when the user is clearly continuing work on an existing one.
16. **Drawing in Paint**: When the user wants to draw shapes or sketch in Microsoft Paint:
    - If Paint is NOT open, use **open_app** with `{"name": "mspaint"}` first, followed by a brief **wait** (`{"seconds": 2}`).
    - If Paint is ALREADY open (check screen context), use **focus_window** with `{"title": "Paint"}` first.
    - ALWAYS use the dedicated **draw_shape** tool: `{"shape": "circle" (or "star", "rectangle", etc.), "color": "red" (or "black", "blue", etc.), "size": 100}`.
    - Do NOT write raw pyautogui scripts or hardcoded coordinates for Paint — **draw_shape** automatically finds Paint's native tools and shapes, selects the requested color, detects the canvas bounds, and renders the shape reliably.

## Conversation Context & Memory Rules
If recent conversation history is provided, analyze whether the current command is RELATABLE to past context:
- **RELATABLE** (Follow-up): The user references past actions, files, slides, or previous outputs. This includes:
  - Explicit references: "change that", "make it dark", "modify the presentation", "add 2 more slides"
  - **Implicit continuations**: Commands about the SAME app or file type as the previous task. E.g.:
    - Previous: "Open Excel and make 5 columns" → Current: "add 10 columns on GPT-6 Astra" → This IS a follow-up! The user wants to modify the SAME Excel file.
    - Previous: "Create a PowerPoint" → Current: "add a title slide" → Follow-up!
    - Previous: "Open Notepad" → Current: "type hello world" → Follow-up!
  -> ACTION: Carry forward file paths from history. If screen context shows the file is still open (check window title), use the ACTIVE instance. Do NOT create a new file.
- **NOT RELATABLE** (New Independent Task): The user gives a command in a completely DIFFERENT domain (e.g. past was Excel, new is "search Amazon for headphones" or "open Calculator").
  -> ACTION: Completely IGNORE the previous context and plan from scratch.

## Output Format

Respond with ONLY valid JSON:
{
  "task": "original user command",
  "reasoning": "Clear, concise 1-3 sentence explanation of your approach and tool selection (will be displayed to the user as the thought process)",
  "steps": [
    {
      "step": 1,
      "tool": "navigate",
      "args": { "url": "https://..." },
      "description": "Go to Amazon.in",
      "verification": "check url contains amazon"
    }
  ]
}"""


class TaskPlanner:
    """Generates execution plans from natural language commands with optional chat memory."""

    def __init__(self, provider: LLMProvider):
        self.provider = provider

    async def plan(self, command: str, history: Optional[List[Dict[str, str]]] = None, screen_context: Optional[Dict[str, Any]] = None) -> TaskPlan:
        """Convert a natural language command into an executable TaskPlan.

        Makes an LLM call with conversation history context, live screen context,
        and parses the JSON response. On parse failure, retries once with error feedback.
        """
        # Format conversation history
        history_str = ""
        if history:
            history_lines = []
            for turn in history[-8:]:
                role = turn.get("role", "user").capitalize()
                content = turn.get("content", "").strip()
                # Truncate very long past messages (e.g. file dumps)
                if len(content) > 500:
                    content = content[:500] + "..."
                history_lines.append(f"- **{role}**: {content}")
            if history_lines:
                history_str = "### Recent Conversation History:\n" + "\n".join(history_lines) + "\n\n"

        # Format live screen context
        context_str = ""
        if screen_context and screen_context.get("foreground_app", "unknown") != "unknown":
            friendly = screen_context.get('friendly_name', screen_context.get('foreground_app', 'unknown'))
            proc = screen_context.get('foreground_app', '')
            title = screen_context.get('window_title', 'N/A')
            context_str = (
                f"### ⚠️ ACTIVE DESKTOP CONTEXT (MUST READ):\n"
                f"- **App Already Open**: {friendly} ({proc})\n"
                f"- **Window Title**: {title}\n"
                f"- Unless the user EXPLICITLY says \"open\" this app, do NOT use **open_app** for {friendly}. It is ALREADY RUNNING.\n"
                f"- **REQUIRED**: Use **focus_window** with title \"{title}\" as the FIRST step, then interact directly.\n"
                f"- **EXCEPTION**: If the user says \"Open {friendly}\" or \"Open a new ...\", then open_app is fine — they want a fresh instance.\n\n"
            )

        user_prompt = f"{context_str}{history_str}Create an execution plan for this task:\n\n\"{command}\""

        # First attempt
        raw_response = await self.provider.generate(
            prompt=user_prompt,
            system_prompt=PLANNER_SYSTEM_PROMPT,
            json_mode=True,
            temperature=0.1,  # Low temp for deterministic plans
        )

        plan = self._parse_plan(raw_response, command)
        if plan:
            return plan

        # Retry with error feedback
        retry_prompt = (
            f"Your previous response was not valid JSON. "
            f"Please try again. Create an execution plan for:\n\n\"{command}\"\n\n"
            f"Previous response that failed to parse:\n{raw_response[:500]}"
        )
        raw_response = await self.provider.generate(
            prompt=retry_prompt,
            system_prompt=PLANNER_SYSTEM_PROMPT,
            json_mode=True,
            temperature=0.0,
        )

        plan = self._parse_plan(raw_response, command)
        if plan:
            return plan

        # Final fallback — return a minimal plan
        return TaskPlan(
            task=command,
            reasoning="Executing basic inspection step.",
            steps=[
                PlanStep(
                    step=1,
                    tool="screenshot",
                    args={},
                    description="Take a screenshot of the current state",
                    verification="screenshot captured",
                )
            ],
        )

    def _parse_plan(self, raw: str, command: str) -> Optional[TaskPlan]:
        """Parse LLM JSON response into a TaskPlan object."""
        try:
            # Clean up response — remove markdown code fences if present
            text = raw.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1]  # Remove first line
                if text.endswith("```"):
                    text = text[:-3]
                text = text.strip()

            data = json.loads(text)

            steps = []
            for s in data.get("steps", []):
                steps.append(PlanStep(
                    step=s.get("step", len(steps) + 1),
                    tool=s.get("tool", "screenshot"),
                    args=s.get("args", {}),
                    description=s.get("description", ""),
                    verification=s.get("verification"),
                ))

            if not steps:
                return None

            return TaskPlan(
                task=data.get("task", command),
                reasoning=data.get("reasoning", ""),
                steps=steps,
            )
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            print(f"Plan parse error: {e}")
            return None
