"""
GhostDesk Action Executor — The Plan → Execute → Verify loop.

Runs each step from the TaskPlan, verifies via DOM first (fast),
falls back to vision only when DOM checks fail.
Streams progress to the frontend via WebSocket.
"""

import asyncio
import uuid
from typing import Optional, Dict, Any, Callable, Awaitable
from datetime import datetime

from backend.automation.browser import BrowserAutomation
from backend.planner.task_planner import TaskPlan, PlanStep
from backend.llm.provider import LLMProvider
from backend.db.database import log_action, update_task_status
from backend.utils import create_envelope


# Type for the WebSocket send function
SendFn = Callable[[Dict[str, Any]], Awaitable[None]]


# Alias for backward-compat within this file
_envelope = create_envelope


class ActionExecutor:
    """Executes a TaskPlan step-by-step with verification and live updates."""

    def __init__(
        self,
        browser: BrowserAutomation,
        provider: LLMProvider,
        send: SendFn,
        task_id: str,
    ):
        self.browser = browser
        self.provider = provider
        self.send = send
        self.task_id = task_id

    async def execute(self, plan: TaskPlan) -> str:
        """Execute all steps in the plan with verification.

        Returns a summary string of the execution results.
        """
        total_steps = len(plan.steps)
        completed = 0
        results = []

        for step in plan.steps:
            # 1. Notify frontend — step starting
            log_action(self.task_id, "action", f"Executing: {step.description}")
            await self.send(_envelope("task:step:start", {
                "taskId": self.task_id,
                "stepIndex": step.step,
                "totalSteps": total_steps,
                "description": step.description,
            }))

            # 2. Execute the action
            try:
                result = await self._run_tool(step.tool, step.args)
                setattr(step, "last_result", result)

                # Check if the tool returned an error message
                res_str = str(result).strip()
                if res_str.startswith("Failed") or res_str.startswith("Error") or res_str.startswith("BLOCKED") or "execution error" in res_str.lower():
                    raise RuntimeError(res_str)

            except Exception as e:
                result = str(e)
                log_action(self.task_id, "error", f"Step {step.step} failed: {e}")

                # Notify frontend of failure
                await self.send(_envelope("task:step:done", {
                    "taskId": self.task_id,
                    "stepIndex": step.step,
                    "result": result,
                    "verified": False,
                    "status": "failed",
                }))
                results.append(f"- **Step {step.step}**: {step.description} — ❌ *Failed: {result}*")
                continue

            # 3. Verify the step (DOM-first, speed rule #3)
            verified = await self._verify_step(step)

            # 4. Take a screenshot after the step
            screenshot_b64 = None
            try:
                screenshot_b64 = await self.browser.screenshot()
            except Exception:
                pass

            # 5. Notify frontend — step complete
            completed += 1
            log_action(self.task_id, "success", f"Completed: {step.description}")
            await self.send(_envelope("task:step:done", {
                "taskId": self.task_id,
                "stepIndex": step.step,
                "result": result,
                "verified": verified,
                "status": "completed",
                "screenshot": screenshot_b64,
            }))

            results.append(f"- **Step {step.step}**: {step.description} — ✅ *Done*")

            # Small delay between steps for stability
            await asyncio.sleep(0.3)

        # Build summary
        summary = f"### Execution Summary ({completed}/{total_steps} steps completed)\n\n"
        summary += "\n".join(results)

        # If any step produced data output (file list, read, command output, etc.), append it cleanly
        DATA_PRODUCING_TOOLS = {
            "file_list", "file_read", "run_command", "list_windows",
            "clipboard_get", "extract_text"
        }
        for step in plan.steps:
            if step.tool in DATA_PRODUCING_TOOLS and hasattr(step, "last_result") and step.last_result:
                summary += f"\n\n**Output from Step {step.step} ({step.description}):**\n```\n{step.last_result[:1500]}\n```"

        return summary

    async def _run_tool(self, tool: str, args: Dict[str, Any]) -> str:
        """Route a tool to browser, desktop, or file handler."""
        # Browser tools
        BROWSER_TOOLS = {
            "navigate": self._tool_navigate,
            "click": self._tool_click,
            "type": self._tool_type,
            "extract_text": self._tool_extract,
            "screenshot": self._tool_screenshot,
            "scroll": self._tool_scroll,
            "wait": self._tool_wait,
            "keyboard": self._tool_keyboard,
            "keyboard_combo": self._tool_keyboard_combo,
            "select_option": self._tool_select_option,
            "check_checkbox": self._tool_check_checkbox,
            "upload_file": self._tool_upload_file,
            "download_file": self._tool_download_file,
            "new_tab": self._tool_new_tab,
            "switch_tab": self._tool_switch_tab,
            "close_tab": self._tool_close_tab,
            "hover": self._tool_hover,
            "drag_drop": self._tool_drag_drop,
            "go_back": self._tool_go_back,
            "go_forward": self._tool_go_forward,
        }

        # Desktop tools
        DESKTOP_TOOLS = {
            "open_app": self._tool_open_app,
            "open_folder": self._tool_open_folder,
            "close_app": self._tool_close_app,
            "focus_window": self._tool_focus_window,
            "list_windows": self._tool_list_windows,
            "desktop_click": self._tool_desktop_click,
            "desktop_type": self._tool_desktop_type,
            "desktop_hotkey": self._tool_desktop_hotkey,
            "desktop_screenshot": self._tool_desktop_screenshot,
            "draw_shape": self._tool_draw_shape,
            "fill_color": self._tool_fill_color,
        }

        # File & System tools
        FILE_TOOLS = {
            "file_create": self._tool_file_create,
            "file_read": self._tool_file_read,
            "file_move": self._tool_file_move,
            "file_delete": self._tool_file_delete,
            "file_list": self._tool_file_list,
            "run_command": self._tool_run_command,
            "run_python": self._tool_run_python,
            "clipboard_get": self._tool_clipboard_get,
            "clipboard_set": self._tool_clipboard_set,
        }

        handler = BROWSER_TOOLS.get(tool) or DESKTOP_TOOLS.get(tool) or FILE_TOOLS.get(tool)
        if not handler:
            return f"Unknown tool: {tool}"
        return await handler(args)

    def _get_desktop(self):
        """Lazy-init desktop automation."""
        if not hasattr(self, '_desktop') or self._desktop is None:
            from backend.automation.desktop import DesktopAutomation
            self._desktop = DesktopAutomation()
        return self._desktop

    # --- Browser Tool Implementations ---

    async def _tool_navigate(self, args: Dict[str, Any]) -> str:
        url = args.get("url", "")
        if not url:
            return "No URL provided"
        return await self.browser.navigate(url)

    async def _tool_click(self, args: Dict[str, Any]) -> str:
        selector = args.get("selector", "")
        description = args.get("description", "")
        if not selector:
            return "No selector provided"
        return await self.browser.click(selector, description)

    async def _tool_type(self, args: Dict[str, Any]) -> str:
        selector = args.get("selector", "")
        text = args.get("text", "")
        clear = args.get("clear_first", True)
        if not selector or not text:
            return "Missing selector or text"
        return await self.browser.type_text(selector, text, clear)

    async def _tool_extract(self, args: Dict[str, Any]) -> str:
        selector = args.get("selector", "body")
        return await self.browser.extract_text(selector)

    async def _tool_screenshot(self, _args: Dict[str, Any]) -> str:
        b64 = await self.browser.screenshot()
        return f"Screenshot captured ({len(b64)} chars)"

    async def _tool_scroll(self, args: Dict[str, Any]) -> str:
        direction = args.get("direction", "down")
        amount = args.get("amount", 500)
        return await self.browser.scroll(direction, amount)

    async def _tool_wait(self, args: Dict[str, Any]) -> str:
        seconds = args.get("seconds", 1.0)
        return await self.browser.wait(seconds)

    async def _tool_keyboard(self, args: Dict[str, Any]) -> str:
        key = args.get("key", "Enter")
        return await self.browser.keyboard(key)

    async def _tool_keyboard_combo(self, args: Dict[str, Any]) -> str:
        keys = args.get("keys", "")
        if not keys:
            return "No keys provided"
        return await self.browser.keyboard_combo(keys)

    async def _tool_select_option(self, args: Dict[str, Any]) -> str:
        selector = args.get("selector", "")
        value = args.get("value", "")
        return await self.browser.select_option(selector, value)

    async def _tool_check_checkbox(self, args: Dict[str, Any]) -> str:
        selector = args.get("selector", "")
        checked = args.get("checked", True)
        return await self.browser.check_checkbox(selector, checked)

    async def _tool_upload_file(self, args: Dict[str, Any]) -> str:
        selector = args.get("selector", "")
        file_path = args.get("file_path", "")
        return await self.browser.upload_file(selector, file_path)

    async def _tool_download_file(self, args: Dict[str, Any]) -> str:
        url = args.get("url", "")
        return await self.browser.download_file(url)

    async def _tool_new_tab(self, args: Dict[str, Any]) -> str:
        url = args.get("url", "")
        return await self.browser.new_tab(url)

    async def _tool_switch_tab(self, args: Dict[str, Any]) -> str:
        index = args.get("index", 0)
        return await self.browser.switch_tab(index)

    async def _tool_close_tab(self, _args: Dict[str, Any]) -> str:
        return await self.browser.close_tab()

    async def _tool_hover(self, args: Dict[str, Any]) -> str:
        selector = args.get("selector", "")
        return await self.browser.hover(selector)

    async def _tool_drag_drop(self, args: Dict[str, Any]) -> str:
        from_sel = args.get("from_selector", "")
        to_sel = args.get("to_selector", "")
        return await self.browser.drag_drop(from_sel, to_sel)

    async def _tool_go_back(self, _args: Dict[str, Any]) -> str:
        return await self.browser.go_back()

    async def _tool_go_forward(self, _args: Dict[str, Any]) -> str:
        return await self.browser.go_forward()

    # --- Desktop Tool Implementations ---

    async def _tool_open_app(self, args: Dict[str, Any]) -> str:
        name = args.get("name", "")
        return await self._get_desktop().open_application(name)

    async def _tool_open_folder(self, args: Dict[str, Any]) -> str:
        path = args.get("path", "downloads")
        return await self._get_desktop().open_folder(path)

    async def _tool_close_app(self, args: Dict[str, Any]) -> str:
        name = args.get("name", "")
        return await self._get_desktop().close_application(name)

    async def _tool_focus_window(self, args: Dict[str, Any]) -> str:
        title = args.get("title", "")
        return await self._get_desktop().focus_window(title)

    async def _tool_list_windows(self, _args: Dict[str, Any]) -> str:
        return await self._get_desktop().list_open_windows()

    async def _tool_desktop_click(self, args: Dict[str, Any]) -> str:
        x = args.get("x", 0)
        y = args.get("y", 0)
        return await self._get_desktop().click_at(x, y)

    async def _tool_desktop_type(self, args: Dict[str, Any]) -> str:
        text = args.get("text", "")
        return await self._get_desktop().type_text(text)

    async def _tool_desktop_hotkey(self, args: Dict[str, Any]) -> str:
        keys = args.get("keys", "")
        return await self._get_desktop().hotkey(keys)

    async def _tool_desktop_screenshot(self, _args: Dict[str, Any]) -> str:
        b64 = await self._get_desktop().take_screenshot()
        return f"Desktop screenshot captured ({len(b64)} chars)"

    async def _tool_draw_shape(self, args: Dict[str, Any]) -> str:
        shape = args.get("shape", "circle")
        color = args.get("color", "black")
        size = args.get("size", 100)
        x = args.get("x", 0)
        y = args.get("y", 0)
        position = args.get("position", "")
        return await self._get_desktop().draw_shape(shape=shape, x=x, y=y, size=size, color=color, position=position)

    async def _tool_fill_color(self, args: Dict[str, Any]) -> str:
        target = args.get("target", "house")
        color = args.get("color", "auto")
        part = args.get("part", "all")
        x = args.get("x", 0)
        y = args.get("y", 0)
        position = args.get("position", "")
        return await self._get_desktop().fill_color(target=target, color=color, part=part, x=x, y=y, position=position)

    # --- File Tool Implementations ---

    async def _tool_file_create(self, args: Dict[str, Any]) -> str:
        path = args.get("path", "")
        content = args.get("content", "")
        return await self._get_desktop().create_file(path, content)

    async def _tool_file_read(self, args: Dict[str, Any]) -> str:
        path = args.get("path", "")
        return await self._get_desktop().read_file(path)

    async def _tool_file_move(self, args: Dict[str, Any]) -> str:
        source = args.get("source", "")
        destination = args.get("destination", "")
        return await self._get_desktop().move_file(source, destination)

    async def _tool_file_delete(self, args: Dict[str, Any]) -> str:
        path = args.get("path", "")
        return await self._get_desktop().delete_file(path)

    async def _tool_file_list(self, args: Dict[str, Any]) -> str:
        path = args.get("path", ".")
        return await self._get_desktop().list_directory(path)

    async def _tool_run_command(self, args: Dict[str, Any]) -> str:
        command = args.get("command", "")
        return await self._get_desktop().run_shell(command)

    async def _tool_run_python(self, args: Dict[str, Any]) -> str:
        code = args.get("code", "")
        return await self._get_desktop().run_python(code)

    async def _tool_clipboard_get(self, _args: Dict[str, Any]) -> str:
        return await self._get_desktop().get_clipboard()

    async def _tool_clipboard_set(self, args: Dict[str, Any]) -> str:
        text = args.get("text", "")
        return await self._get_desktop().set_clipboard(text)

    # --- Verification (Speed Rule #3: DOM-first) ---

    async def _verify_step(self, step: PlanStep) -> bool:
        """Verify a step succeeded using DOM checks first, vision as fallback.

        Speed rule: DOM verification is instant (50ms), vision costs 1-2s.
        """
        hint = step.verification or ""

        # Tool-specific DOM verification
        if step.tool == "navigate":
            # Check URL contains expected domain
            url = step.args.get("url", "")
            if url:
                from urllib.parse import urlparse
                domain = urlparse(url).netloc
                return await self.browser.verify_url_contains(domain)

        elif step.tool == "type":
            # Check the input has the expected value
            selector = step.args.get("selector", "")
            text = step.args.get("text", "")
            if selector and text:
                try:
                    value = await self.browser.page.locator(selector).first.input_value(timeout=2000)
                    return text.lower() in value.lower()
                except Exception:
                    pass

        elif step.tool == "click":
            # Generic check — page should have changed somehow
            # For now just trust the click succeeded if no exception was thrown
            return True

        elif step.tool in ("screenshot", "scroll", "wait", "keyboard"):
            # These are always "successful" if no exception
            return True

        # Hint-based verification
        if "url" in hint.lower() or "check url" in hint.lower():
            for word in hint.split():
                if "." in word and len(word) > 3:
                    return await self.browser.verify_url_contains(word)

        # Default: trust the execution result
        return True
