"""
GhostDesk Browser Automation -- Playwright wrapper with DOM-first element discovery.

Speed optimization: always try DOM selectors before vision.
DOM/a11y (90%) -> Vision fallback (8%) -> Raw coordinates (2%)
"""

import sys
import os
from pathlib import Path

# Ensure backend package can be imported regardless of working directory
_backend_parent = str(Path(__file__).resolve().parent.parent.parent)
if _backend_parent not in sys.path:
    sys.path.insert(0, _backend_parent)

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import asyncio
import base64
from typing import Optional, List, Dict, Any

from playwright.async_api import async_playwright, Browser, BrowserContext, Page, Playwright

try:
    from backend.db.database import get_setting
except (ImportError, ModuleNotFoundError):
    try:
        from ghostdesk.backend.db.database import get_setting
    except (ImportError, ModuleNotFoundError):
        def get_setting(key: str, default: Any = "") -> Any:
            return default

try:
    from backend.config import APP_DATA_DIR
except (ImportError, ModuleNotFoundError):
    try:
        from ghostdesk.backend.config import APP_DATA_DIR
    except (ImportError, ModuleNotFoundError):
        APP_DATA_DIR = Path.home() / ".ghostdesk"


class BrowserAutomation:
    """Attach to an explicitly enabled Chrome session or an opted-in persistent demo browser."""

    CDP_PORT = 9222
    def __init__(self):
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        self._launch_lock = asyncio.Lock()
        self._tab_ids = {}
        self.session_mode = "disconnected"

    @property
    def page(self) -> Page:
        if not self._page:
            raise RuntimeError("Browser not launched. Call launch() first.")
        return self._page

    @property
    def is_launched(self) -> bool:
        return self._page is not None and not self._page.is_closed()

    # --- Chrome Process Helpers ---

    @staticmethod
    def _is_cdp_available() -> bool:
        """Check if Chrome is already listening on the CDP port."""
        import socket
        try:
            with socket.create_connection(("127.0.0.1", BrowserAutomation.CDP_PORT), timeout=1):
                return True
        except (ConnectionRefusedError, OSError, TimeoutError):
            return False

    @staticmethod
    def _find_chrome_exe() -> str:
        """Find the Chrome executable on this system."""
        import sys, os
        if sys.platform == 'win32':
            candidates = [
                os.path.join(os.environ.get('PROGRAMFILES', ''), 'Google', 'Chrome', 'Application', 'chrome.exe'),
                os.path.join(os.environ.get('PROGRAMFILES(X86)', ''), 'Google', 'Chrome', 'Application', 'chrome.exe'),
                os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Google', 'Chrome', 'Application', 'chrome.exe'),
            ]
        elif sys.platform == 'darwin':
            candidates = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome']
        else:
            candidates = ['/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium-browser']
        for c in candidates:
            if os.path.isfile(c):
                return c
        return 'chrome'  # Rely on PATH

    @staticmethod
    def _get_chrome_user_data_dir() -> str:
        """Read the real profile location; never copy cookies or alter the profile."""
        if sys.platform == 'win32':
            return str(Path(os.environ.get('LOCALAPPDATA', '')) / 'Google' / 'Chrome' / 'User Data')
        if sys.platform == 'darwin':
            return str(Path.home() / 'Library' / 'Application Support' / 'Google' / 'Chrome')
        return str(Path.home() / '.config' / 'google-chrome')

    @staticmethod
    def _active_endpoint(user_data_dir):
        """Chrome 144+ publishes the user-enabled debug endpoint here."""
        import re
        file = Path(user_data_dir) / 'DevToolsActivePort'
        if not file.is_file():
            return None
        lines = [line.strip() for line in file.read_text(encoding='utf-8').splitlines() if line.strip()]
        if len(lines) != 2 or not lines[0].isdigit() or not 0 < int(lines[0]) < 65536:
            raise RuntimeError('Invalid Chrome debugging endpoint. Toggle Remote debugging in Chrome and retry.')
        if not re.fullmatch(r'/devtools/browser/[A-Za-z0-9_-]+', lines[1]):
            raise RuntimeError('Unexpected Chrome debugging endpoint path.')
        return f'ws://127.0.0.1:{int(lines[0])}{lines[1]}'

    @staticmethod
    def _matches_target(page_url: str, target_url: str) -> bool:
        from urllib.parse import unquote, urlparse
        page = urlparse(page_url)
        target = urlparse(target_url)
        if page.scheme in {'http', 'https'} and target.scheme in {'http', 'https'}:
            return page.hostname == target.hostname
        if page.scheme == target.scheme == 'file':
            return unquote(page.path).casefold() == unquote(target.path).casefold()
        return page_url == target_url

    async def _choose_existing_page(self, target_url: Optional[str] = None):
        contexts = self._browser.contexts if self._browser else ([self._context] if self._context else [])
        pages = [p for c in contexts for p in c.pages if not p.is_closed()]
        if target_url:
            related = [p for p in pages if self._matches_target(p.url, target_url)]
            chosen = None
            for page in related:
                try:
                    if await page.evaluate('document.visibilityState') == 'visible':
                        chosen = page
                        break
                except Exception:
                    continue
            chosen = chosen or (related[0] if related else None)
            if chosen:
                self._page, self._context = chosen, chosen.context
                await chosen.bring_to_front()
                return
            if not contexts:
                raise RuntimeError('Chrome has no available browser context. Open a tab and retry.')
            self._context = contexts[0]
            self._page = await self._context.new_page()
            await self._page.goto(target_url, wait_until='domcontentloaded', timeout=30000)
            await self._page.bring_to_front()
            return
        candidates = [p for p in pages if p.url.startswith(('https://', 'http://', 'file://'))]
        chosen = None
        for page in candidates:
            try:
                if await page.evaluate('document.visibilityState') == 'visible':
                    chosen = page
            except Exception:
                continue
        chosen = chosen or (candidates[-1] if candidates else (pages[-1] if pages else None))
        if chosen:
            self._page, self._context = chosen, chosen.context
        else:
            if not contexts:
                raise RuntimeError('Chrome has no available browser context. Open a tab and retry.')
            self._context = contexts[0]
            self._page = await self._context.new_page()

    async def launch(self, headless: Optional[bool] = None, target_url: Optional[str] = None) -> None:
        """Reuse a tab for the requested site, or open one without disturbing unrelated tabs."""
        async with self._launch_lock:
            mode = get_setting('browser_session_mode', 'existing')
            if self.session_mode not in ('disconnected', mode):
                await self.close()
            if self.is_launched:
                if target_url and not self._matches_target(self.page.url, target_url):
                    await self._choose_existing_page(target_url)
                return
            if self._browser and self._browser.is_connected():
                await self._choose_existing_page(target_url)
                return
            if self._playwright:
                await self._playwright.stop()
                self._playwright = None
            self._playwright = await async_playwright().start()
            try:
                if mode == 'demo':
                    await self._launch_playwright_fallback(False if headless is None else headless)
                    self.session_mode = 'demo'
                    if target_url:
                        await self._choose_existing_page(target_url)
                    return
                endpoint = self._active_endpoint(self._get_chrome_user_data_dir())
                if not endpoint:
                    # Also support a Chrome explicitly launched on the conventional CDP port.
                    import httpx
                    try:
                        async with httpx.AsyncClient(trust_env=False, timeout=2) as client:
                            response = await client.get(f'http://127.0.0.1:{self.CDP_PORT}/json/version')
                            response.raise_for_status()
                            metadata = response.json()
                            if 'Chrome' not in metadata.get('Browser', ''):
                                raise ValueError('Port is not Chrome')
                        endpoint = f'http://127.0.0.1:{self.CDP_PORT}'
                    except Exception:
                        raise RuntimeError('Open chrome://inspect/#remote-debugging in your signed-in Chrome, enable Remote debugging, then click Connect browser in GhostDesk. Accept Chrome\'s Allow dialog. No browser was restarted.')
                self._browser = await self._playwright.chromium.connect_over_cdp(endpoint, timeout=60000)
                await self._choose_existing_page(target_url)
                self.session_mode = 'existing'
            except Exception:
                if self._playwright:
                    await self._playwright.stop()
                self._playwright = self._browser = self._context = self._page = None
                self.session_mode = 'disconnected'
                raise

    async def list_tabs(self):
        import uuid
        contexts = self._browser.contexts if self._browser else ([self._context] if self._context else [])
        pages = [p for context in contexts for p in context.pages if not p.is_closed()]
        self._tab_ids = {key: page for key, page in self._tab_ids.items() if page in pages}
        result = []
        for page in pages:
            key = next((key for key, value in self._tab_ids.items() if value is page), None)
            if key is None:
                key = uuid.uuid4().hex
                self._tab_ids[key] = page
            try: title = await page.title()
            except Exception: title = page.url
            result.append(dict(id=key, title=title, url=page.url, selected=page is self._page))
        return result

    async def select_tab(self, tab_id):
        page = self._tab_ids.get(tab_id)
        if page is None or page.is_closed():
            raise ValueError('That tab was closed. Refresh the tab list.')
        self._page, self._context = page, page.context
        await page.bring_to_front()

    async def _launch_playwright_fallback(self, headless: bool) -> None:
        """Last-resort fallback: use Playwright's managed browser if CDP fails entirely."""
        # APP_DATA_DIR is imported at top
        import os

        launch_args = [
            "--disable-blink-features=AutomationControlled",
            "--disable-infobars",
            "--start-maximized",
            "--no-first-run",
            "--no-default-browser-check",
        ]

        profile_dir = str(APP_DATA_DIR / "browser_profile")
        os.makedirs(profile_dir, exist_ok=True)

        try:
            self._context = await self._playwright.chromium.launch_persistent_context(
                user_data_dir=profile_dir,
                channel="chrome",
                headless=headless,
                no_viewport=True,
                args=launch_args,
            )
        except Exception:
            self._context = await self._playwright.chromium.launch_persistent_context(
                user_data_dir=profile_dir,
                headless=headless,
                viewport={"width": 1366, "height": 768},
                args=launch_args,
            )

        if self._context.pages:
            self._page = self._context.pages[0]
        else:
            self._page = await self._context.new_page()
        print("Using the persistent GhostDesk demo browser; sign in here once before the demonstration.")

    async def close(self) -> None:
        """Disconnect CDP without closing the user's Chrome windows."""
        if self.session_mode == 'demo' and self._context:
            await self._context.close()
        if self._playwright:
            await self._playwright.stop()
        self._playwright = self._browser = self._context = self._page = None
        self._tab_ids.clear()
        self.session_mode = 'disconnected'

    # --- Core Actions ---

    def _sanitize_selector(self, selector: str) -> str:
        """Clean up LLM-generated CSS selector syntax errors."""
        import re
        sel = selector.strip()
        # Remove trailing wildcards, commas, or dangling operators: e.g. "input[...]*", "button, "
        sel = re.sub(r'[\*\+\~>\,\s]+$', '', sel)
        # Remove invalid wildcard right after closing bracket: e.g. ]* or ]+
        sel = re.sub(r'\][\*\+~]+', ']', sel)
        return sel.strip()

    async def navigate(self, url: str) -> str:
        """Navigate to a URL and wait for the page to load.
        Automatically detects 404 / Page Not Found and recovers by navigating to the base domain.
        """
        try:
            if self.page.url == url:
                return f"Already at {url}"
            await self.page.goto(url, wait_until="domcontentloaded", timeout=30000)
            try:
                await self.page.wait_for_load_state("networkidle", timeout=3000)
            except Exception:
                # networkidle can timeout on heavy dynamic pages -- that's expected
                pass
        except Exception as e:
            return f"Navigation failed to {url}: {e}"

        # Check for 404 / Page Not Found
        try:
            title = (await self.page.title()).lower()
            is_404 = any(kw in title for kw in ["page not found", "404 not found", "not found", "404 -"])
            if is_404:
                from urllib.parse import urlparse
                parsed = urlparse(url)
                if parsed.scheme and parsed.netloc and parsed.path and parsed.path != "/":
                    base_url = f"{parsed.scheme}://{parsed.netloc}"
                    print(f"Detected 404 on {url}, recovering to base URL: {base_url}")
                    await self.page.goto(base_url, wait_until="domcontentloaded", timeout=20000)
                    return f"Navigated to {base_url} (recovered from 404 at {parsed.path})"
        except Exception:
            pass

        return f"Navigated to {self.page.url}"

    def _extract_click_keywords(self, selector: str, description: str) -> list:
        """Extract meaningful keywords for finding clickable buttons/links."""
        import re
        keywords = []
        combined = f"{description} {selector}"

        # Quoted strings: 'Compare', "Search"
        quoted = re.findall(r"""['"]([^'"]+)['"]""", combined)
        keywords.extend(quoted)

        # Common action terms in tech/shopping sites
        ACTION_WORDS = [
            "compare", "search", "submit", "apply", "filter", "go",
            "next", "continue", "done", "buy", "cart", "view",
            "sort", "add"
        ]
        combined_lower = combined.lower()
        for word in ACTION_WORDS:
            if word in combined_lower and word not in [k.lower() for k in keywords]:
                keywords.append(word.capitalize())

        # If selector is a simple word (not CSS punctuation)
        if not any(c in selector for c in '[]#.>+~:='):
            s_clean = selector.strip()
            if s_clean and s_clean.lower() not in [k.lower() for k in keywords]:
                keywords.append(s_clean)

        return keywords

    async def click(self, selector: str, description: str = "") -> str:
        """Click an element with a robust multi-strategy fallback chain:
        1. Cleaned direct CSS selector(s) (handles comma-separated lists, tests visibility)
        2. Semantic keywords from description/selector (e.g. 'Compare', 'Search', 'Submit')
        3. Role-based matching (button, link, tab, menuitem)
        4. Text content matching (exact & fuzzy)
        5. Attributes (aria-label, title, value)
        6. Dropdown / autocomplete suggestions list (if user is looking for an option)
        7. Force-click & dispatchEvent fallback
        """
        clean_sel = self._sanitize_selector(selector)
        sub_selectors = [self._sanitize_selector(s) for s in clean_sel.split(",") if s.strip()]

        async def _try_click(el, strat: str) -> Optional[str]:
            try:
                if await el.count() > 0:
                    first_el = el.first
                    try:
                        await first_el.scroll_into_view_if_needed(timeout=2000)
                        await first_el.click(timeout=4000)
                        return f"Clicked via {strat}: {description or selector}"
                    except Exception:
                        try:
                            await first_el.click(force=True, timeout=2000)
                            return f"Force-clicked via {strat}: {description or selector}"
                        except Exception:
                            await first_el.dispatch_event("click")
                            return f"Dispatched click via {strat}: {description or selector}"
            except Exception:
                pass
            return None

        # Strategy 1: Direct CSS selector(s) -- try visible instances first
        for s in sub_selectors:
            try:
                res = await _try_click(self.page.locator(f"{s}:visible"), f"CSS ({s}:visible)")
                if res:
                    return res
                res = await _try_click(self.page.locator(s), f"CSS ({s})")
                if res:
                    return res
            except Exception:
                pass

        # Strategy 2: Semantic keywords from description and selector
        keywords = self._extract_click_keywords(selector, description)
        for kw in keywords:
            # Try button/link by role
            for role in ["button", "link", "tab", "menuitem"]:
                res = await _try_click(self.page.get_by_role(role, name=kw, exact=False), f"role={role} name='{kw}'")
                if res:
                    return res

            # Try visible clickable elements with text
            res = await _try_click(
                self.page.locator(f'button:has-text("{kw}"):visible, a:has-text("{kw}"):visible, [role="button"]:has-text("{kw}"):visible, input[type="submit"][value*="{kw}" i]:visible, input[type="button"][value*="{kw}" i]:visible'),
                f"element with text '{kw}'"
            )
            if res:
                return res

            # Try aria-label or title
            res = await _try_click(
                self.page.locator(f'[aria-label*="{kw}" i]:visible, [title*="{kw}" i]:visible'),
                f"aria/title '{kw}'"
            )
            if res:
                return res

            # General text match -- only for meaningful keywords (not generic prepositions or stop words)
            STOP_WORDS = {"from", "to", "in", "on", "at", "by", "for", "with", "about", "the", "a", "an", "and", "or", "of", "search", "into"}
            if kw.lower() not in STOP_WORDS and len(kw) >= 3:
                # Prefer clickable elements containing text
                res = await _try_click(self.page.locator(f':is(button, a, [role="button"], label, li, td, span[onclick], div[onclick]):has-text("{kw}"):visible'), f"interactive text '{kw}'")
                if res:
                    return res
                res = await _try_click(self.page.get_by_text(kw, exact=False), f"text '{kw}'")
                if res:
                    return res

        # Strategy 3: Dropdown / Autocomplete suggestion matching (if open on page)
        try:
            suggestion_selectors = (
                '[role="listbox"] [role="option"]:visible, '
                '[role="option"]:visible, '
                '[data-tid*="search-result"]:visible, '
                '.autocomplete-suggestions div:visible, '
                'ul.ui-autocomplete li:visible, '
                '.search-suggestions li:visible, '
                '.dropdown-menu li:visible, '
                '.suggest-list li:visible, '
                'li[role="option"]:visible'
            )
            suggestions = self.page.locator(suggestion_selectors)
            if await suggestions.count() > 0:
                # If we have keywords (like a contact name or option name), look for matching option first!
                for kw in keywords:
                    if len(kw) >= 3:
                        by_kw = suggestions.filter(has_text=kw)
                        if await by_kw.count() > 0:
                            res = await _try_click(by_kw.first, f"autocomplete suggestion matching '{kw}'")
                            if res:
                                return res
                # Otherwise click the first suggestion if selector/description indicated a suggestion
                is_suggestion_intent = any(w in (description + " " + selector).lower() for w in ["suggest", "option", "result", "dropdown", "contact", "select"])
                if is_suggestion_intent:
                    res = await _try_click(suggestions.first, "autocomplete suggestion dropdown (first item)")
                    if res:
                        return res
        except Exception:
            pass

        # Strategy 4: Placeholder match (for input buttons or fields)
        for s in sub_selectors:
            res = await _try_click(self.page.get_by_placeholder(s), f"placeholder '{s}'")
            if res:
                return res

        # Strategy 5: Chat / Message Composer fallback
        is_msg_click = any(w in (selector + " " + description).lower() for w in ["message", "chat", "type a message", "composer", "ckeditor"])
        if is_msg_click:
            msg_els = self.page.locator(
                'div[contenteditable="true"]:visible, '
                '[role="textbox"]:visible, '
                'div[data-tid*="ckeditor"]:visible, '
                'div.ck-editor__editable:visible, '
                'div[aria-label*="message" i]:visible, '
                'div[aria-label*="Type" i]:visible, '
                'textarea[placeholder*="message" i]:visible, '
                'textarea:visible'
            )
            try:
                if await msg_els.count() > 0:
                    res = await _try_click(msg_els.first, "visible chat composer")
                    if res:
                        return res
            except Exception:
                pass

        return f"Failed to find element: {selector}"

    async def type_text(self, selector: str, text: str, clear_first: bool = True, description: str = "") -> str:
        """Type text into an input field.

        Uses a robust multi-strategy fallback chain:
        1. Cleaned CSS selector(s)
        2. Placeholder text match (from selector & description)
        3. aria-label match
        4. Label text association
        5. Role-based (textbox/searchbox/combobox)
        6. Smart nth-visible-input (inspects both selector & description for ordinal hints)
        7. General visible text/search input fallback
        8. Click + keyboard type fallback
        """
        clean_sel = self._sanitize_selector(selector)
        sub_selectors = [self._sanitize_selector(s) for s in clean_sel.split(",") if s.strip()]

        async def _fill(el, strategy_name: str) -> str:
            """Fill an element and return success message."""
            try:
                await el.scroll_into_view_if_needed(timeout=2000)
            except Exception:
                pass

            # Detect contenteditable or rich-text editors (Teams, Slack, WhatsApp, Gmail)
            is_contenteditable = False
            try:
                is_contenteditable = await el.evaluate(
                    "e => e.isContentEditable || e.getAttribute('contenteditable') === 'true' || "
                    "e.getAttribute('role') === 'textbox' || e.classList.contains('ck-editor__editable')"
                )
            except Exception:
                pass

            if is_contenteditable:
                try:
                    await el.click(force=True, timeout=2000)
                    if clear_first:
                        await self.page.keyboard.press("Control+a")
                        await self.page.keyboard.press("Backspace")
                    await self.page.keyboard.type(text, delay=25)
                    return f"Typed '{text}' into rich editor {selector} (via {strategy_name})"
                except Exception:
                    pass

            # Check if element is readonly (common on travel sites like MakeMyTrip/Goibibo where clicking triggers an active overlay)
            try:
                is_readonly = await el.evaluate("e => e.readOnly || e.hasAttribute('readonly')")
                if is_readonly:
                    await el.click(force=True, timeout=2000)
                    await asyncio.sleep(0.5)
                    active_overlays = self.page.locator(
                        'input.react-autosuggest__input:visible, '
                        'input[placeholder*="To" i]:not([readonly]):visible, '
                        'input[placeholder*="From" i]:not([readonly]):visible, '
                        'input[type="text"]:not([readonly]):visible, '
                        'input[type="search"]:not([readonly]):visible, '
                        '[role="combobox"]:not([readonly]):visible'
                    )
                    if await active_overlays.count() > 0:
                        active_el = active_overlays.first
                        if clear_first:
                            try:
                                await active_el.fill("")
                            except Exception:
                                pass
                        await active_el.fill(text)
                        return f"Typed '{text}' into active input overlay (after clicking readonly {selector})"
            except Exception:
                pass

            if clear_first:
                try:
                    await el.fill("")
                except Exception:
                    pass
            try:
                await el.fill(text)
                return f"Typed '{text}' into {selector} (via {strategy_name})"
            except Exception:
                # Fallback to click + keyboard type if direct fill fails
                try:
                    await el.click(force=True, timeout=2000)
                    if clear_first:
                        await self.page.keyboard.press("Control+a")
                        await self.page.keyboard.press("Backspace")
                    await self.page.keyboard.type(text, delay=30)
                    val = await el.input_value(timeout=1000)
                    if text.lower() in val.lower():
                        return f"Typed '{text}' into {selector} (via {strategy_name})"
                except Exception:
                    pass

            return f"Failed to type into {selector}: element did not accept text"

        # --- Strategy 1: Direct CSS selector(s) ---
        for s in sub_selectors:
            try:
                el = self.page.locator(f"{s}:visible").first
                if await el.count() > 0:
                    return await _fill(el, f"CSS ({s}:visible)")
                el = self.page.locator(s).first
                if await el.count() > 0:
                    return await _fill(el, f"CSS ({s})")
            except Exception:
                pass

        # Combine hints from both selector and description
        placeholder_texts = self._extract_placeholder_hints(f"{selector} {description}")

        # --- Strategy 2: Placeholder match ---
        for ph in placeholder_texts:
            try:
                element = self.page.get_by_placeholder(ph, exact=False).first
                if await element.count() > 0:
                    return await _fill(element, f"placeholder '{ph}'")
            except Exception:
                pass

        # --- Strategy 3: aria-label match ---
        for ph in placeholder_texts:
            try:
                element = self.page.locator(f'[aria-label*="{ph}" i]').first
                if await element.count() > 0:
                    return await _fill(element, f"aria-label '{ph}'")
            except Exception:
                pass

        # --- Strategy 4: Label text association ---
        for ph in placeholder_texts:
            try:
                element = self.page.get_by_label(ph, exact=False).first
                if await element.count() > 0:
                    return await _fill(element, f"label '{ph}'")
            except Exception:
                pass

        # --- Strategy 5: Role-based (textbox/searchbox/combobox) ---
        for ph in placeholder_texts:
            for role in ["textbox", "searchbox", "combobox"]:
                try:
                    element = self.page.get_by_role(role, name=ph).first
                    if await element.count() > 0:
                        return await _fill(element, f"role={role} name='{ph}'")
                except Exception:
                    pass

        # --- Strategy 6: Smart nth-visible-input / Message Composer Fallback ---
        is_message_intent = any(w in (selector + " " + description).lower() for w in [
            "message", "chat", "reply", "compose", "ckeditor", "contenteditable", "comment", "saying", "text box"
        ])

        if is_message_intent:
            message_candidates = self.page.locator(
                'div[contenteditable="true"]:visible, '
                '[role="textbox"]:visible, '
                'div[data-tid*="ckeditor"]:visible, '
                'div.ck-editor__editable:visible, '
                'div[aria-label*="message" i]:visible, '
                'div[aria-label*="Type" i]:visible, '
                'textarea[placeholder*="message" i]:visible, '
                'textarea:visible'
            )
            try:
                count = await message_candidates.count()
                if count > 0:
                    element = message_candidates.first
                    return await _fill(element, f"visible message composer ({count} found)")
            except Exception:
                pass

        # For normal form inputs (guarded so message intent never types into a search bar!)
        all_visible_inputs = self.page.locator(
            'input[type="text"]:visible, '
            'input[type="search"]:visible, '
            'input:not([type]):visible, '
            'input[type=""]:visible, '
            'textarea:visible'
        )
        if not is_message_intent:
            target_index = self._detect_input_index(f"{selector} {description}")
            try:
                count = await all_visible_inputs.count()
                if count > 0:
                    idx_to_use = target_index if (target_index >= 0 and target_index < count) else 0
                    element = all_visible_inputs.nth(idx_to_use)
                    return await _fill(element, f"visible input #{idx_to_use + 1} of {count}")
            except Exception:
                pass

            # --- Strategy 7: Click + keyboard type on any empty input ---
            try:
                count = await all_visible_inputs.count()
                for idx in range(count):
                    el = all_visible_inputs.nth(idx)
                    val = await el.input_value(timeout=1000)
                    if not val.strip():
                        await el.click(timeout=2000)
                        await self.page.keyboard.type(text, delay=50)
                        return f"Typed '{text}' into empty input #{idx + 1} (via keyboard fallback)"
            except Exception:
                pass

        return f"Failed to find input: {selector}"

    def _extract_placeholder_hints(self, selector: str) -> list:
        """Extract meaningful text hints from a CSS selector string or description.

        Examples:
            "input[placeholder='Second']"  -> ['Second']
            "input[placeholder='Phone 2'], #search_box2" -> ['Phone 2', 'Second', 'search']
            "Samsung Galaxy S25 Ultra" -> ['Samsung Galaxy S25 Ultra']
        """
        import re
        hints = []

        # Extract quoted values from placeholder='...' or placeholder="..."
        quoted = re.findall(r"""placeholder\s*[=~*|^$]*=\s*['"]([^'"]+)['"]""", selector, re.IGNORECASE)
        hints.extend(quoted)

        # Extract from aria-label
        aria = re.findall(r"""aria-label\s*[=~*|^$]*=\s*['"]([^'"]+)['"]""", selector, re.IGNORECASE)
        hints.extend(aria)

        # Extract common field keywords from description
        FIELD_KEYWORDS = ["mobile", "phone", "search", "laptop", "product", "item", "query", "compare"]
        sel_lower = selector.lower()
        for kw in FIELD_KEYWORDS:
            if kw in sel_lower and kw not in [h.lower() for h in hints]:
                hints.append(kw)

        # If it's just plain text (not a CSS selector), use it directly
        if not any(c in selector for c in '[]#.>+~:='):
            hints.append(selector.strip())

        # Deduplicate while preserving order
        seen = set()
        unique = []
        for h in hints:
            h = h.strip()
            if h and h.lower() not in seen:
                seen.add(h.lower())
                unique.append(h)
        return unique if unique else [selector.strip()]

    def _detect_input_index(self, selector: str) -> int:
        """Detect which input index (0-based) a selector or description is targeting.

        Returns -1 if no index hint is found.

        Detects patterns like:
            'first', 'Second', 'Phone 2', '#search_box2',
            'input:nth-of-type(2)', 'second phone comparison field'
        """
        import re
        sel_lower = selector.lower()

        # Explicit nth-of-type or nth-child
        nth_match = re.search(r'nth-(?:of-type|child)\((\d+)\)', sel_lower)
        if nth_match:
            return int(nth_match.group(1)) - 1  # Convert 1-based to 0-based

        # Numbered IDs/names like #search_box2, #input2, name="phone2"
        id_match = re.search(r'[#\[](?:search_?box|input|field|phone)[\-_]?(\d+)', sel_lower)
        if id_match:
            return int(id_match.group(1)) - 1

        # Ordinal words (check first/second/etc. in selector or description!)
        ordinals = {'first': 0, 'second': 1, 'third': 2, 'fourth': 3, 'fifth': 4}
        for word, idx in ordinals.items():
            if re.search(rf'\b{word}\b', sel_lower):
                return idx

        # "Phone 2", "input 3", "slot 1", etc.
        num_match = re.search(r'(?:phone|input|field|box|slot|comparison)\s*(\d+)', sel_lower)
        if num_match:
            return int(num_match.group(1)) - 1

        return -1

    async def extract_text(self, selector: str = "body") -> str:
        """Extract text content from an element or collection of elements with resilient multi-card extraction and scroll awareness."""
        try:
            if selector == "body":
                text = await self.page.inner_text("body")
                return text[:8000] if len(text) > 8000 else text

            # 1. Multi-element locator attempt (e.g. cards, list items, options)
            try:
                locator = self.page.locator(selector)
                count = await locator.count()
                if count > 1:
                    items = []
                    # Collect up to 8 distinct cards/options so user gets a rich comparison
                    for i in range(min(count, 8)):
                        try:
                            t = await locator.nth(i).inner_text(timeout=1500)
                            if t and t.strip():
                                cleaned = t.strip()
                                # Avoid exact duplicate cards
                                if not any(cleaned[:30] == existing[:30] for existing in items):
                                    items.append(cleaned)
                        except Exception:
                            continue
                    if items:
                        joined = "\n\n--- OPTION ---\n\n".join(items)
                        return joined[:8000]
                elif count == 1:
                    text = await locator.first.inner_text(timeout=3000)
                    if text and text.strip():
                        return text[:8000] if len(text) > 8000 else text
            except Exception:
                pass

            # 2. If comma-separated, try each sub-selector individually
            if "," in selector:
                for sub_sel in selector.split(","):
                    sub_sel = sub_sel.strip()
                    if not sub_sel:
                        continue
                    try:
                        locator = self.page.locator(sub_sel)
                        count = await locator.count()
                        if count > 1:
                            items = []
                            for i in range(min(count, 8)):
                                try:
                                    t = await locator.nth(i).inner_text(timeout=1000)
                                    if t and t.strip():
                                        items.append(t.strip())
                                except Exception:
                                    continue
                            if items:
                                return "\n\n--- OPTION ---\n\n".join(items)[:8000]
                        elif count == 1:
                            text = await locator.first.inner_text(timeout=1500)
                            if text and text.strip():
                                return text[:8000] if len(text) > 8000 else text
                    except Exception:
                        continue

            # 3. Smart travel / booking site fallback (e.g. RedBus, IRCTC, MakeMyTrip)
            current_url = self.page.url.lower()
            if "redbus" in current_url:
                try:
                    # Extract top bus results using JavaScript DOM query across all visible/loaded cards
                    bus_data = await self.page.evaluate('''() => {
                        const candidates = document.querySelectorAll(
                            "[class*='bus-item'], [class*='busCard'], [class*='tuple'], [class*='travels'], .row-sec, div.clearfix"
                        );
                        const results = [];
                        for (const el of candidates) {
                            const text = el.innerText ? el.innerText.trim() : '';
                            if (text && (text.includes('\u20b9') || text.includes('Rs') || text.includes('View seats') || text.includes('Seats') || text.includes(':'))) {
                                if (!results.some(r => r.substring(0, 35) === text.substring(0, 35))) {
                                    results.push(text);
                                }
                            }
                            if (results.length >= 8) break;
                        }
                        if (results.length > 0) {
                            return results.join('\\n\\n--- BUS OPTION ---\\n\\n');
                        }
                        return '';
                    }''')
                    if bus_data and bus_data.strip():
                        return bus_data[:8000]
                except Exception:
                    pass

            # 4. General fallback: extract from main or body
            main_el = self.page.locator("main, #root, #app, [role='main']").first
            try:
                text = await main_el.inner_text(timeout=2000)
                if text and text.strip():
                    return text[:8000] if len(text) > 8000 else text
            except Exception:
                pass

            body_text = await self.page.inner_text("body")
            return body_text[:8000] if len(body_text) > 8000 else body_text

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
        if not self.is_launched or not self._context:
            return "Failed: Browser is not launched"
        new_page = await self._context.new_page()
        self._page = new_page
        if url:
            await self.navigate(url)
        return f"Opened new tab{' at ' + url if url else ''}"

    async def switch_tab(self, index: int = 0) -> str:
        """Switch to a tab by index (0-based)."""
        if not self.is_launched or not self._context:
            return "Failed: Browser is not launched"
        pages = self._context.pages
        if 0 <= index < len(pages):
            self._page = pages[index]
            await self._page.bring_to_front()
            return f"Switched to tab {index}: {self._page.url}"
        return f"Failed: Tab index {index} out of range (have {len(pages)} tabs)"

    async def close_tab(self) -> str:
        """Close the current tab and switch to the previous one."""
        if not self.is_launched or not self._context or not self._page:
            return "Failed: Browser is not launched"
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
            return f"Dragged {from_selector} -> {to_selector}"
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
        This is used for DOM-first element finding -- much faster than vision.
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
