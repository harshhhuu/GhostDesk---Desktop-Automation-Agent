"""
GhostDesk Browser Automation — Playwright wrapper with DOM-first element discovery.

Speed optimization: always try DOM selectors before vision.
DOM/a11y (90%) → Vision fallback (8%) → Raw coordinates (2%)
"""

import asyncio
import base64
from typing import Optional, List, Dict, Any

from playwright.async_api import async_playwright, Browser, BrowserContext, Page, Playwright


class BrowserAutomation:
    """Manages a headless Chromium browser for automated task execution."""

    def __init__(self):
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None

    @property
    def page(self) -> Page:
        if not self._page:
            raise RuntimeError("Browser not launched. Call launch() first.")
        return self._page

    @property
    def is_launched(self) -> bool:
        return self._page is not None and not self._page.is_closed()

    async def launch(self, headless: Optional[bool] = None) -> None:
        """Launch persistent Chrome browser context. Preserves all logins, cookies, and tabs."""
        if self.is_launched:
            return

        from backend.db.database import get_setting
        from backend.config import APP_DATA_DIR

        if headless is None:
            # Default to False (visible browser) so you can see it working!
            headless = get_setting("browser_headless", "false").lower() == "true"

        profile_dir = APP_DATA_DIR / "browser_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)

        self._playwright = await async_playwright().start()

        # 1. First attempt: Attach to existing open Chrome if running with --remote-debugging-port=9222
        try:
            self._browser = await self._playwright.chromium.connect_over_cdp(
                "http://127.0.0.1:9222",
                slow_mo=250 if not headless else 0,
            )
            self._context = self._browser.contexts[0] if self._browser.contexts else await self._browser.new_context()
            self._page = await self._context.new_page()
            print("🚀 Attached directly to your existing open Chrome (port 9222) with all your logged-in accounts!")
            return
        except Exception:
            # Chrome not running with CDP, fallback to dedicated persistent profile
            pass

        launch_args = [
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
            "--disable-infobars",
        ]

        # Try opening with installed Google Chrome channel first so it feels like your native browser
        try:
            self._context = await self._playwright.chromium.launch_persistent_context(
                user_data_dir=str(profile_dir),
                channel="chrome",
                headless=headless,
                slow_mo=250 if not headless else 0,
                viewport={"width": 1366, "height": 768},
                args=launch_args,
            )
            browser_name = "Google Chrome"
        except Exception as e:
            print(f"Could not launch Chrome channel ({e}), falling back to Chromium")
            self._context = await self._playwright.chromium.launch_persistent_context(
                user_data_dir=str(profile_dir),
                headless=headless,
                slow_mo=250 if not headless else 0,
                viewport={"width": 1366, "height": 768},
                args=launch_args,
            )
            browser_name = "Chromium"

        if len(self._context.pages) > 0:
            self._page = self._context.pages[0]
        else:
            self._page = await self._context.new_page()

        mode_str = "headless" if headless else "visible"
        print(f"Browser launched ({mode_str} {browser_name} with persistent profile at {profile_dir})")

    async def close(self) -> None:
        """Close the browser context and clean up."""
        if self._context:
            await self._context.close()
        if self._playwright:
            await self._playwright.stop()
        self._page = None
        self._context = None
        self._browser = None
        self._playwright = None
        print("Browser closed")

    # --- Core Actions ---

    async def navigate(self, url: str) -> str:
        """Navigate to a URL and wait for the page to load."""
        try:
            await self.page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await self.page.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            # networkidle can timeout on heavy pages — that's ok
            pass
        return f"Navigated to {self.page.url}"

    async def click(self, selector: str, description: str = "") -> str:
        """Click an element. Tries multiple selector strategies."""
        try:
            # Strategy 1: Direct CSS selector
            element = self.page.locator(selector).first
            if await element.count() > 0:
                await element.click(timeout=5000)
                return f"Clicked: {description or selector}"
        except Exception:
            pass

        try:
            # Strategy 2: Text content match
            element = self.page.get_by_text(selector, exact=False).first
            if await element.count() > 0:
                await element.click(timeout=5000)
                return f"Clicked by text: {description or selector}"
        except Exception:
            pass

        try:
            # Strategy 3: Role + name (accessibility)
            element = self.page.get_by_role("button", name=selector).first
            if await element.count() > 0:
                await element.click(timeout=5000)
                return f"Clicked by role: {description or selector}"
        except Exception:
            pass

        try:
            # Strategy 4: Placeholder match (for inputs)
            element = self.page.get_by_placeholder(selector).first
            if await element.count() > 0:
                await element.click(timeout=5000)
                return f"Clicked by placeholder: {description or selector}"
        except Exception:
            pass

        return f"Failed to find element: {selector}"

    async def type_text(self, selector: str, text: str, clear_first: bool = True) -> str:
        """Type text into an input field."""
        try:
            # Try CSS selector first
            element = self.page.locator(selector).first
            if await element.count() == 0:
                # Fallback to placeholder
                element = self.page.get_by_placeholder(selector).first

            if await element.count() > 0:
                if clear_first:
                    await element.fill("")
                await element.fill(text)
                return f"Typed '{text}' into {selector}"
        except Exception as e:
            return f"Failed to type into {selector}: {e}"

        return f"Failed to find input: {selector}"

    async def extract_text(self, selector: str = "body") -> str:
        """Extract text content from an element."""
        try:
            if selector == "body":
                text = await self.page.inner_text("body")
            else:
                element = self.page.locator(selector).first
                text = await element.inner_text(timeout=5000)

            # Truncate to avoid huge payloads
            return text[:3000] if len(text) > 3000 else text
        except Exception as e:
            return f"Failed to extract text: {e}"

    async def screenshot(self) -> str:
        """Take a screenshot and return as base64 PNG string."""
        img_bytes = await self.page.screenshot(type="png", full_page=False)
        return base64.b64encode(img_bytes).decode("utf-8")

    async def scroll(self, direction: str = "down", amount: int = 500) -> str:
        """Scroll the page up or down."""
        delta = amount if direction == "down" else -amount
        await self.page.mouse.wheel(0, delta)
        await asyncio.sleep(0.5)  # Let content load
        return f"Scrolled {direction} by {amount}px"

    async def wait(self, seconds: float = 1.0) -> str:
        """Wait for a specified duration."""
        await asyncio.sleep(seconds)
        return f"Waited {seconds}s"

    async def keyboard(self, key: str) -> str:
        """Press a keyboard key."""
        await self.page.keyboard.press(key)
        return f"Pressed key: {key}"

    # --- Advanced Browser Actions (Phase 3) ---

    async def keyboard_combo(self, keys: str) -> str:
        """Press a keyboard combination like Ctrl+A, Ctrl+C, Ctrl+V, Ctrl+S."""
        parts = [k.strip() for k in keys.split("+")]
        # Hold modifier keys, press the last key
        modifiers = parts[:-1]
        final_key = parts[-1]

        for mod in modifiers:
            await self.page.keyboard.down(mod)
        await self.page.keyboard.press(final_key)
        for mod in reversed(modifiers):
            await self.page.keyboard.up(mod)

        return f"Pressed combo: {keys}"

    async def select_option(self, selector: str, value: str) -> str:
        """Select an option from a dropdown <select> element."""
        try:
            element = self.page.locator(selector).first
            await element.select_option(value=value, timeout=5000)
            return f"Selected option '{value}' in {selector}"
        except Exception:
            try:
                await element.select_option(label=value, timeout=5000)
                return f"Selected option by label '{value}' in {selector}"
            except Exception as e:
                return f"Failed to select option: {e}"

    async def check_checkbox(self, selector: str, checked: bool = True) -> str:
        """Toggle a checkbox on or off."""
        try:
            element = self.page.locator(selector).first
            if checked:
                await element.check(timeout=5000)
            else:
                await element.uncheck(timeout=5000)
            return f"{'Checked' if checked else 'Unchecked'}: {selector}"
        except Exception as e:
            return f"Failed to toggle checkbox: {e}"

    async def upload_file(self, selector: str, file_path: str) -> str:
        """Upload a file via an <input type='file'> element."""
        try:
            element = self.page.locator(selector).first
            await element.set_input_files(file_path, timeout=5000)
            return f"Uploaded file '{file_path}' to {selector}"
        except Exception as e:
            return f"Failed to upload file: {e}"

    async def download_file(self, url: str = "") -> str:
        """Download a file. If url is given, navigates to it. Otherwise triggers download on current page."""
        import os
        downloads_dir = os.path.expanduser("~/Downloads")

        try:
            async with self.page.expect_download(timeout=30000) as download_info:
                if url:
                    await self.page.goto(url)
                else:
                    pass  # Assume a download is already being triggered
            download = await download_info.value
            save_path = os.path.join(downloads_dir, download.suggested_filename)
            await download.save_as(save_path)
            return f"Downloaded: {save_path}"
        except Exception as e:
            return f"Download failed: {e}"

    async def new_tab(self, url: str = "") -> str:
        """Open a new tab, optionally navigating to a URL."""
        new_page = await self._context.new_page()
        self._page = new_page
        if url:
            await self.navigate(url)
        return f"Opened new tab{' at ' + url if url else ''}"

    async def switch_tab(self, index: int = 0) -> str:
        """Switch to a tab by index (0-based)."""
        pages = self._context.pages
        if 0 <= index < len(pages):
            self._page = pages[index]
            await self._page.bring_to_front()
            return f"Switched to tab {index}: {self._page.url}"
        return f"Tab index {index} out of range (have {len(pages)} tabs)"

    async def close_tab(self) -> str:
        """Close the current tab and switch to the previous one."""
        pages = self._context.pages
        if len(pages) <= 1:
            return "Cannot close the last remaining tab"
        url = self._page.url
        await self._page.close()
        self._page = self._context.pages[-1]
        await self._page.bring_to_front()
        return f"Closed tab ({url}), switched to {self._page.url}"

    async def hover(self, selector: str) -> str:
        """Hover over an element to trigger tooltips or menus."""
        try:
            element = self.page.locator(selector).first
            if await element.count() > 0:
                await element.hover(timeout=5000)
                return f"Hovering over: {selector}"
        except Exception:
            pass
        try:
            element = self.page.get_by_text(selector, exact=False).first
            if await element.count() > 0:
                await element.hover(timeout=5000)
                return f"Hovering over text: {selector}"
        except Exception as e:
            return f"Failed to hover: {e}"
        return f"Element not found for hover: {selector}"

    async def drag_drop(self, from_selector: str, to_selector: str) -> str:
        """Drag an element and drop it onto another."""
        try:
            source = self.page.locator(from_selector).first
            target = self.page.locator(to_selector).first
            await source.drag_to(target, timeout=5000)
            return f"Dragged {from_selector} → {to_selector}"
        except Exception as e:
            return f"Drag and drop failed: {e}"

    async def get_page_title(self) -> str:
        """Get the current page title."""
        return await self.page.title()

    async def go_back(self) -> str:
        """Navigate back in browser history."""
        await self.page.go_back(wait_until="domcontentloaded", timeout=10000)
        return f"Went back to {self.page.url}"

    async def go_forward(self) -> str:
        """Navigate forward in browser history."""
        await self.page.go_forward(wait_until="domcontentloaded", timeout=10000)
        return f"Went forward to {self.page.url}"

    # --- DOM-First Element Discovery (Speed Rule #1) ---

    async def get_page_elements(self) -> List[Dict[str, str]]:
        """Get all visible interactive elements on the page.

        Returns a list of elements with their selector, tag, text, and role.
        This is used for DOM-first element finding — much faster than vision.
        """
        elements = await self.page.evaluate("""() => {
            const interactiveSelectors = 'a, button, input, select, textarea, [role="button"], [role="link"], [role="tab"], [onclick]';
            const els = document.querySelectorAll(interactiveSelectors);
            const results = [];

            for (const el of els) {
                // Skip hidden elements
                const rect = el.getBoundingClientRect();
                if (rect.width === 0 || rect.height === 0) continue;
                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden') continue;

                // Build a useful selector
                let selector = '';
                if (el.id) {
                    selector = '#' + el.id;
                } else if (el.name) {
                    selector = `[name="${el.name}"]`;
                } else if (el.getAttribute('aria-label')) {
                    selector = `[aria-label="${el.getAttribute('aria-label')}"]`;
                } else if (el.className && typeof el.className === 'string') {
                    selector = el.tagName.toLowerCase() + '.' + el.className.trim().split(/\\s+/).join('.');
                } else {
                    selector = el.tagName.toLowerCase();
                }

                results.push({
                    selector: selector,
                    tag: el.tagName.toLowerCase(),
                    type: el.type || '',
                    text: (el.innerText || el.value || el.placeholder || el.getAttribute('aria-label') || '').substring(0, 100),
                    role: el.getAttribute('role') || '',
                    href: el.href || '',
                });
            }

            return results.slice(0, 50);  // Cap at 50 elements
        }""")

        return elements

    # --- Verification Helpers (Speed Rule #3) ---

    async def verify_url_contains(self, expected: str) -> bool:
        """Check if the current URL contains the expected string."""
        return expected.lower() in self.page.url.lower()

    async def verify_element_exists(self, selector: str) -> bool:
        """Check if an element exists on the page."""
        try:
            count = await self.page.locator(selector).count()
            return count > 0
        except Exception:
            return False

    async def verify_element_text(self, selector: str, expected: str) -> bool:
        """Check if an element contains expected text."""
        try:
            text = await self.page.locator(selector).first.inner_text(timeout=3000)
            return expected.lower() in text.lower()
        except Exception:
            return False

    async def get_current_url(self) -> str:
        """Get the current page URL."""
        return self.page.url
