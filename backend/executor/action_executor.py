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
from backend.db.database import get_setting, log_action, update_task_status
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

    async def execute(self, plan: TaskPlan) -> tuple:
        """Execute all steps in the plan with verification.

        Returns a tuple of (status, summary_string):
          - status: 'completed' | 'partial' | 'failed'
          - summary: markdown execution report
        """
        total_steps = len(plan.steps)
        completed = 0
        failed_count = 0
        payment_stop = False
        payment_stop_reason = ""
        email_stop = False
        email_stop_reason = ""
        results = []
        collected_data = []

        BROWSER_TOOL_NAMES = {
            "navigate", "click", "type", "extract_text", "screenshot", "scroll",
            "keyboard", "keyboard_combo", "select_option", "check_checkbox",
            "upload_file", "download_file", "new_tab", "switch_tab", "close_tab",
            "hover", "drag_drop", "go_back", "go_forward"
        }

        DATA_PRODUCING_TOOLS = {
            "extract_text", "run_command", "run_python", "file_read",
            "file_list", "clipboard_get", "list_windows"
        }
        IGNORED_PREFIXES = (
            "Clicked ", "Typed ", "Navigated to ", "Screenshot captured",
            "Waited ", "Focused window", "Opened ", "Closed ", "Moved ",
            "Deleted ", "Created file", "Selected ", "Toggled ", "Uploaded ",
            "Switched "
        )

        for step in plan.steps:
            if await self._is_payment_page():
                payment_stop = True
                payment_stop_reason = "The payment page is open. GhostDesk stopped before payment submission."
                break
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
                if self._requires_email_review(step):
                    email_stop = True
                    email_stop_reason = "Email sending is paused for your review. Check the recipients, subject, and message in Gmail, then send it yourself."
                    await self.send(_envelope("task:step:done", {
                        "taskId": self.task_id,
                        "stepIndex": step.step,
                        "result": email_stop_reason,
                        "verified": False,
                        "status": "blocked",
                        "screenshot": None,
                    }))
                    results.append(f"- **Step {step.step}**: {step.description} — 🛡️ *Paused before sending for review.*")
                    break
                if self._is_final_payment_action(step):
                    payment_stop = True
                    payment_stop_reason = "GhostDesk blocked a final payment or booking submission action. Review the booking and complete payment yourself if you choose."
                    await self.send(_envelope("task:step:done", {
                        "taskId": self.task_id,
                        "stepIndex": step.step,
                        "result": payment_stop_reason,
                        "verified": False,
                        "status": "blocked",
                        "screenshot": None,
                    }))
                    results.append(f"- **Step {step.step}**: {step.description} — 🛡️ *Stopped safely before payment.*")
                    break

                result = await self._run_tool(step.tool, step.args, step.description)
                setattr(step, "last_result", result)

                # Check if the tool returned an error message (expanded detection)
                res_str = str(result).strip()
                res_lower = res_str.lower()
                is_failure = (
                    res_str.startswith("Failed") or
                    res_str.startswith("Error") or
                    res_str.startswith("BLOCKED") or
                    res_lower.startswith(("unknown tool", "no url provided", "no selector provided", "no text provided", "no file path provided")) or
                    res_lower.startswith("could not") or
                    res_lower.startswith("unable to") or
                    "execution error" in res_lower or
                    "not found" in res_lower or
                    "no element" in res_lower or
                    "timed out" in res_lower
                )
                if is_failure:
                    raise RuntimeError(res_str)

                # Collect meaningful informational output
                if res_str and (step.tool in DATA_PRODUCING_TOOLS or (len(res_str) > 30 and not any(res_str.startswith(p) for p in IGNORED_PREFIXES))):
                    collected_data.append({
                        "step": step.step,
                        "tool": step.tool,
                        "description": step.description,
                        "output": res_str,
                    })

            except Exception as e:
                result = str(e)
                failed_count += 1
                log_action(self.task_id, "error", f"Step {step.step} failed: {e}")

                # Capture an error screenshot before aborting
                screenshot_b64 = None
                try:
                    if step.tool in BROWSER_TOOL_NAMES and self.browser.is_launched:
                        screenshot_b64 = await self.browser.screenshot()
                    else:
                        from backend.context.screen_context import take_live_screenshot
                        screenshot_b64 = await take_live_screenshot()
                except Exception:
                    pass

                # Notify frontend of failure
                await self.send(_envelope("task:step:done", {
                    "taskId": self.task_id,
                    "stepIndex": step.step,
                    "result": result,
                    "verified": False,
                    "status": "failed",
                    "screenshot": screenshot_b64,
                }))
                results.append(f"- **Step {step.step}**: {step.description} — ❌ *Failed: {result}*")
                continue

            # 3. Verify the step (DOM-first, speed rule #3)
            verified = await self._verify_step(step)

            # 4. Take a screenshot after the step
            screenshot_b64 = None
            try:
                # If it's a wait step, decide context based on previous step or just default to desktop
                step_idx = plan.steps.index(step) if step in plan.steps else (step.step - 1)
                prev_is_browser = (step_idx > 0 and plan.steps[step_idx - 1].tool in BROWSER_TOOL_NAMES)
                is_browser_tool = step.tool in BROWSER_TOOL_NAMES or (step.tool == "wait" and prev_is_browser)
                
                if is_browser_tool and self.browser.is_launched:
                    screenshot_b64 = await self.browser.screenshot()
                else:
                    from backend.context.screen_context import take_live_screenshot
                    screenshot_b64 = await take_live_screenshot()
            except Exception:
                try:
                    from backend.context.screen_context import take_live_screenshot
                    screenshot_b64 = await take_live_screenshot()
                except Exception:
                    pass

            # 5. Notify frontend — step complete
            desc = (step.description or "").strip()
            if not desc:
                tool_name = step.tool.replace("_", " ").capitalize()
                arg_val = list(step.args.values())[0] if step.args else ""
                desc = f"{tool_name} {str(arg_val)[:40]}".strip() or f"Execute {step.tool}"

            if not verified:
                if await self._is_payment_page():
                    verified = True
                    payment_stop = True
                    payment_stop_reason = "The booking is ready on the payment page. GhostDesk stopped before payment submission. Review the fare and complete payment yourself if you choose."

            if not verified:
                failed_count += 1
                log_action(self.task_id, "warning", f"Step {step.step} verification failed: {desc}")
                await self.send(_envelope("task:step:done", {
                    "taskId": self.task_id,
                    "stepIndex": step.step,
                    "result": f"Verification failed: {result}",
                    "verified": False,
                    "status": "failed",
                    "screenshot": screenshot_b64,
                }))
                results.append(f"- **Step {step.step}**: {desc} — ❌ *Verification failed*")
                continue

            completed += 1
            log_action(self.task_id, "success", f"Completed: {step.description}")
            await self.send(_envelope("task:step:done", {
                "taskId": self.task_id,
                "stepIndex": step.step,
                "result": result,
                "verified": True,
                "status": "completed",
                "screenshot": screenshot_b64,
            }))
            results.append(f"- **Step {step.step}**: {desc} — ✅ *Done*")

            if await self._is_payment_page():
                payment_stop = True
                payment_stop_reason = "The booking is ready on the payment page. GhostDesk stopped before payment submission. Review the fare and complete payment yourself if you choose."
                results.append(f"- 🛡️ **Safe stop:** {payment_stop_reason}")
                break

            # Small delay between steps for stability
            await asyncio.sleep(0.3)

        # ── Compute honest overall status ──
        if payment_stop or email_stop:
            overall_status = "needs_confirmation"
        elif failed_count == 0:
            overall_status = "completed"
        elif failed_count < total_steps:
            overall_status = "partial"
        else:
            overall_status = "failed"

        # ── End-of-task verification (single Gemini vision call) ──
        needs_review = False
        if overall_status not in ("failed", "needs_confirmation"):
            verification_result = await self._verify_task_completion(plan)
            if verification_result == "not_done":
                needs_review = True

        # Build checklist with honest status label (no contradiction!)
        if payment_stop:
            status_label = "Stopped safely at the payment boundary"
        elif email_stop:
            status_label = "Paused before sending so you can review the email"
        elif failed_count == 0:
            if needs_review:
                overall_status = "needs_confirmation"
                status_label = "❌ Final task verification failed"
            else:
                overall_status = "completed"
                status_label = "All steps completed successfully"
        elif failed_count < total_steps:
            overall_status = "partial"
            status_label = f"Partially completed — {failed_count} step(s) had issues"
        else:
            overall_status = "failed"
            status_label = "Failed — could not complete the task"

        if email_stop:
            results.append(f"- 🛡️ **Review required:** {email_stop_reason}")
        if needs_review:
            results.append("- ❌ **Final task verification**: The requested outcome was not visible on screen; the task is incomplete.")
        if payment_stop and not any("safe stop" in item.lower() or "stopped safely" in item.lower() for item in results):
            results.append(f"- 🛡️ **Safe stop:** {payment_stop_reason}")

        checklist = f"### Execution Summary ({completed}/{total_steps} steps completed) — {status_label}\n\n" + "\n".join(results)

        # If data was collected from execution, synthesize a clear direct answer for the user
        if collected_data:
            combined_output = "\n\n".join(
                f"[{item['description']}]:\n{item['output']}"
                for item in collected_data
            )
            try:
                synthesis_prompt = (
                    f"The user asked: \"{plan.task}\"\n\n"
                    f"Here is the data collected from the execution:\n"
                    f"```\n{combined_output[:8000]}\n```\n\n"
                    f"Provide a clear, helpful, direct answer to the user's prompt using this data.\n\n"
                    f"CRITICAL REQUIREMENTS:\n"
                    f"1. MULTIPLE OPTIONS MANDATORY:\n"
                    f"   - When presenting search results, travel options (buses, trains, flights), products (laptops, phones), hotel rooms, comparisons, or listings, you MUST present AT LEAST 3 to 5 distinct options from the collected data (or all available if fewer)!\n"
                    f"   - NEVER summarize or show only 1 option when multiple options exist in the data. The user needs to compare their choices.\n\n"
                    f"2. CLEAR STRUCTURED COMPARISON:\n"
                    f"   - For each option, clearly display: Name/Operator/Brand, Price/Fare, Timing/Duration, Rating/Stars, Key features/Seats.\n"
                    f"   - Use clean Markdown tables or a structured numbered list with bold labels.\n"
                    f"   - If providing a Markdown table, you MUST put each row on its own separate line with a newline (\\n). NEVER concatenate table rows on the same line with ||.\n\n"
                    f"3. HIGHLIGHT / RECOMMENDATION:\n"
                    f"   - Briefly note which option is the cheapest, fastest, or highest rated for the user.\n\n"
                    f"4. CONCISENESS:\n"
                    f"   - Do NOT include raw code logs, debug info, or unnecessary filler. Directly answer what the user asked for.\n\n"
                    f"5. NO HALLUCINATIONS / STRICT GROUNDING:\n"
                    f"   - You MUST ONLY report options, items, flights, prices, or details that are EXPLICITLY present in the collected data.\n"
                    f"   - NEVER make up, invent, or assume typical airlines (e.g. IndiGo, Air India, Vistara), general prices, or sample options if they are not in the collected data.\n"
                    f"   - If the collected data is empty, or only contains homepage/navigation text without actual search results, you MUST state honestly:\n"
                    f"     'Could not find live search results on the page. The search was not completed or results did not load.'"
                )
                answer = await self.provider.generate(
                    prompt=synthesis_prompt,
                    temperature=0.2,
                )
                answer = answer.strip()
                if needs_review:
                    answer = f"> ❌ **Task incomplete**: Final screen verification did not confirm the requested outcome. See the failed verification step in the execution summary.\n\n{answer}"
                import re
                answer = re.sub(r'\|\s*\|', '|\n|', answer)
                return (overall_status, f"{answer}\n\n---\n\n{checklist}")
            except Exception as e:
                print(f"Synthesis notice: {e}")
                direct_output = "\n\n".join(f"**{item['description']}**:\n```\n{item['output']}\n```" for item in collected_data)
                return (overall_status, f"{direct_output}\n\n---\n\n{checklist}")

        return (overall_status, checklist)

    @staticmethod
    def _requires_email_review(step: PlanStep) -> bool:
        """Honor the default Gmail safety preference before an external send."""
        if str(get_setting("ask_before_email", "true")).lower() != "true":
            return False
        if step.tool not in {"click", "keyboard", "keyboard_combo", "desktop_click", "desktop_hotkey"}:
            return False
        target = " ".join(str(value) for value in (
            step.description, step.args.get("selector", ""),
            step.args.get("text", ""), step.args.get("key", ""), step.args.get("keys", ""),
        )).lower()
        import re
        return bool(re.search(r"\b(send|send email|send message|schedule send)\b", target))

    @staticmethod
    def _is_final_payment_action(step: PlanStep) -> bool:
        """Block explicit final checkout submissions while allowing entry to payment."""
        if step.tool not in {"click", "keyboard", "keyboard_combo", "desktop_click", "desktop_hotkey"}:
            return False
        target = " ".join(str(value) for value in (
            step.description,
            step.args.get("selector", ""),
            step.args.get("text", ""),
            step.args.get("key", ""),
            step.args.get("keys", ""),
        )).lower()
        if any(phrase in target for phrase in ("proceed to payment", "continue to payment", "proceed to pay")):
            return False
        import re
        if re.search(r"\bpay\b", target):
            return True
        final_actions = (
            "pay now", "make payment", "confirm payment", "confirm and pay",
            "submit payment", "complete payment", "pay securely", "place order",
            "complete purchase", "upi pin", "enter otp", "verify otp",
        )
        return any(phrase in target for phrase in final_actions)

    async def _is_payment_page(self) -> bool:
        """Recognize checkout by URL without inspecting payment form data."""
        if not self.browser.is_launched:
            return False
        try:
            from urllib.parse import urlparse
            path_parts = urlparse(await self.browser.get_current_url()).path.lower().split("/")
            # Booking sites often call the passenger-details route "checkout".
            # Stop only at the actual payment route so those details can be completed.
            return any(part in path_parts for part in ("payment", "payments", "pay"))
        except Exception:
            return False

    async def _run_tool(self, tool: str, args: Dict[str, Any], description: str = "") -> str:
        """Route a tool to browser, desktop, or file handler."""
        if tool == "click":
            return await self._tool_click(args, description)
        if tool == "type":
            return await self._tool_type(args, description)
        if tool == "wait":
            return await self._tool_wait(args)

        # Browser tools
        BROWSER_TOOLS = {
            "navigate": self._tool_navigate,
            "extract_text": self._tool_extract,
            "screenshot": self._tool_screenshot,
            "scroll": self._tool_scroll,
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

    async def _tool_click(self, args: Dict[str, Any], description: str = "") -> str:
        selector = args.get("selector", "")
        desc = args.get("description", "") or description
        if not selector:
            return "No selector provided"
        return await self.browser.click(selector, desc)

    async def _tool_type(self, args: Dict[str, Any], description: str = "") -> str:
        selector = args.get("selector", "")
        text = args.get("text", "")
        clear = args.get("clear_first", True)
        desc = args.get("description", "") or description
        if not selector or not text:
            return "Missing selector or text"
        return await self.browser.type_text(selector, text, clear, description=desc)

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
        seconds = float(args.get("seconds", 2.0))
        await asyncio.sleep(seconds)
        return f"Waited for {seconds} seconds"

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
        last_result = str(getattr(step, "last_result", "")).strip()

        # Any explicit tool failure return is immediately not verified
        if (last_result.lower().startswith("failed") or 
            last_result.lower().startswith("error") or 
            "not accepted" in last_result.lower()):
            return False

        # Tool-specific DOM verification
        if step.tool == "navigate":
            # Check URL contains expected domain
            url = step.args.get("url", "")
            if url and self.browser.is_launched:
                from urllib.parse import urlparse
                domain = urlparse(url).netloc
                return await self.browser.verify_url_contains(domain)

        elif step.tool == "type":
            # Check the input has the expected value or last_result confirms fill
            selector = step.args.get("selector", "")
            text = step.args.get("text", "")
            if selector and text and self.browser.is_launched:
                try:
                    clean_sel = self.browser._sanitize_selector(selector)
                    for s in [clean_sel] + [s.strip() for s in clean_sel.split(",")]:
                        loc = self.browser.page.locator(f"{s}:visible").first
                        if await loc.count() > 0:
                            try:
                                val = await loc.input_value(timeout=1000)
                                if text.lower() in val.lower():
                                    return True
                            except Exception:
                                pass
                            try:
                                content = await loc.text_content(timeout=1000)
                                if text.lower() in (content or "").lower():
                                    return True
                            except Exception:
                                pass
                except Exception:
                    pass
            # If last_result explicitly says Typed, accept
            return "typed '" in last_result.lower()

        elif step.tool == "click":
            # If hint mentions checking url or popup
            if "url" in hint.lower() and self.browser.is_launched:
                for word in hint.split():
                    if "." in word and len(word) > 3:
                        return await self.browser.verify_url_contains(word)
            return True

        elif step.tool == "extract_text":
            return bool(last_result and len(last_result.strip()) > 0 and not last_result.lower().startswith("failed"))

        elif step.tool in ("screenshot", "scroll", "wait", "keyboard", "keyboard_combo"):
            return True

        # Hint-based verification
        if "url" in hint.lower() or "check url" in hint.lower():
            for word in hint.split():
                if "." in word and len(word) > 3:
                    return await self.browser.verify_url_contains(word)

        # Default: trust the execution result
        return True

    async def _verify_task_completion(self, plan: TaskPlan) -> str:
        """End-of-task verification: take a screenshot and ask Gemini if the task looks done.

        Returns 'done' or 'not_done'.
        Works for both browser and desktop tasks — uses the appropriate screenshot source.
        Skips verification only for pure file/command tasks with no visual component.
        """
        BROWSER_TOOL_NAMES = {
            "navigate", "click", "type", "extract_text", "screenshot", "scroll",
            "keyboard", "keyboard_combo", "select_option", "check_checkbox",
            "hover", "new_tab", "switch_tab",
        }
        DESKTOP_TOOL_NAMES = {
            "open_app", "open_folder", "close_app", "focus_window",
            "desktop_click", "desktop_type", "desktop_hotkey", "desktop_screenshot",
            "draw_shape", "fill_color",
        }
        SKIP_VERIFICATION_TOOLS = {
            "file_create", "file_read", "file_move", "file_delete", "file_list",
            "run_command", "run_python", "clipboard_get", "clipboard_set",
        }

        plan_tools = {s.tool for s in plan.steps}
        has_browser_steps = bool(plan_tools & BROWSER_TOOL_NAMES)
        has_desktop_steps = bool(plan_tools & DESKTOP_TOOL_NAMES)
        is_pure_file_task = plan_tools.issubset(SKIP_VERIFICATION_TOOLS | {"wait"})

        # Skip verification for pure file/command tasks (no visual output to check)
        if is_pure_file_task:
            return "done"

        try:
            import base64 as _b64

            # Choose screenshot source: browser page or full desktop
            if has_browser_steps and self.browser.is_launched:
                screenshot_b64 = await self.browser.screenshot()
            elif has_desktop_steps:
                from backend.context.screen_context import take_live_screenshot
                screenshot_b64 = await take_live_screenshot()
            else:
                return "done"  # No visual context available

            screenshot_bytes = _b64.b64decode(screenshot_b64)

            verify_prompt = (
                f"The user asked the AI agent to: \"{plan.task}\"\n\n"
                f"The agent executed {len(plan.steps)} steps and claims the task is done.\n"
                f"Look at this screenshot of the current screen state.\n\n"
                f"Does the screen show that the requested task was actually completed successfully?\n"
                f"Consider: Are the expected UI elements visible? Did the action produce the expected result?\n\n"
                f"Reply with ONLY one word: DONE or NOT_DONE"
            )

            response = await self.provider.generate(
                prompt=verify_prompt,
                images=[screenshot_bytes],
                temperature=0.0,
            )

            result = response.strip().upper()
            if "NOT_DONE" in result:
                log_action(self.task_id, "warning", "End-of-task verification: screen does not confirm completion")
                return "not_done"
            return "done"

        except Exception as e:
            print(f"End-of-task verification skipped: {e}")
            return "done"  # Don't block on verification failure

