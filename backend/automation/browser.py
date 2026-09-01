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
