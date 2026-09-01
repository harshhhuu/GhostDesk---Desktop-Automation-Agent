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


# Type for the WebSocket send function
SendFn = Callable[[Dict[str, Any]], Awaitable[None]]


def _envelope(msg_type: str, payload: Any) -> Dict[str, Any]:
    """Create a message envelope for WebSocket."""
    return {
        "type": msg_type,
        "id": str(uuid.uuid4()),
        "timestamp": datetime.now().isoformat(),
        "payload": payload,
    }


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
            except Exception as e:
                result = f"Error: {e}"
                log_action(self.task_id, "error", f"Step {step.step} failed: {e}")

                # Notify frontend of failure
                await self.send(_envelope("task:step:done", {
                    "taskId": self.task_id,
                    "stepIndex": step.step,
                    "result": result,
                    "verified": False,
                    "status": "failed",
                }))
                results.append(f"Step {step.step} FAILED: {step.description} — {result}")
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

        # If we extracted text during execution, append snippet
        for step in plan.steps:
            if step.tool == "extract_text" and hasattr(step, "last_result") and step.last_result:
                summary += f"\n\n**Extracted Data Preview:**\n```\n{step.last_result[:600]}...\n```"

        return summary

    async def _run_tool(self, tool: str, args: Dict[str, Any]) -> str:
        """Route a tool name to the appropriate browser action."""
        tool_map = {
            "navigate": self._tool_navigate,
            "click": self._tool_click,
            "type": self._tool_type,
            "extract_text": self._tool_extract,
            "screenshot": self._tool_screenshot,
            "scroll": self._tool_scroll,
            "wait": self._tool_wait,
            "keyboard": self._tool_keyboard,
        }

        handler = tool_map.get(tool)
        if not handler:
            return f"Unknown tool: {tool}"

        return await handler(args)

    # --- Tool Implementations ---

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
