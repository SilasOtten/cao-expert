from __future__ import annotations

import asyncio
import logging
import random
import sys
from dataclasses import dataclass, field
from urllib.parse import urlparse

from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    async_playwright,
)

from .config import Settings

logger = logging.getLogger(__name__)


class ScopeViolation(RuntimeError):
    """Raised when the browser navigates outside the allowed chat scope."""


class ChatTimeout(RuntimeError):
    """Raised when an answer doesn't arrive in time."""


@dataclass
class ClientSelectors:
    """DOM selectors. Defaults are heuristics; override via env if the UI differs."""

    input: str = "textarea, [role='textbox'], [contenteditable='true']"
    send_button: str = (
        "button[type='submit'], "
        "button:has-text('Verstuur'), "
        "button:has-text('Verzend'), "
        "button:has-text('Send')"
    )
    stop_button: str = (
        "button:has-text('Stop'), "
        "button[aria-label*='stop' i]"
    )
    assistant_messages: str = (
        "[data-role='assistant'], "
        ".message.assistant, "
        ".assistant-message, "
        "[data-author='assistant']"
    )
    cao_selector: str = (
        "[data-testid='cao-selector'], "
        "select[name*='cao' i], "
        "[role='combobox'][aria-label*='cao' i]"
    )


@dataclass
class CaoExpertClient:
    settings: Settings
    selectors: ClientSelectors = field(default_factory=ClientSelectors)

    _playwright: Playwright | None = None
    _browser: Browser | None = None
    _context: BrowserContext | None = None
    _page: Page | None = None

    async def start(self) -> None:
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=False)
        self._context = await self._browser.new_context()
        self._page = await self._context.new_page()
        self._page.on("framenavigated", self._on_navigation)

        login_url = f"{self.settings.cao_expert_url.rstrip('/')}/login"
        await self._page.goto(login_url)

        print(
            "\n>> Log nu zelf in in het geopende browservenster.\n"
            ">> Zorg dat je op de chatpagina bent en druk dan Enter in deze terminal.",
            flush=True,
        )
        await asyncio.get_event_loop().run_in_executor(None, sys.stdin.readline)

        self._assert_in_scope()
        logger.info("session ready: %s", self._page.url)

    async def stop(self) -> None:
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def __aenter__(self) -> "CaoExpertClient":
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.stop()

    async def switch_cao(self, naam: str) -> None:
        self._assert_in_scope()
        page = self._require_page()

        selector = page.locator(self.selectors.cao_selector).first
        if await selector.count() == 0:
            logger.warning("no CAO-selector found in UI; skipping switch to %r", naam)
            return

        try:
            await selector.click(timeout=5000)
            option = page.get_by_role("option", name=naam, exact=False).first
            if await option.count() > 0:
                await option.click(timeout=5000)
                logger.info("switched CAO to %r", naam)
            else:
                logger.warning("CAO option %r not found; leaving current selection", naam)
        except Exception as e:
            logger.warning("failed to switch CAO to %r: %s", naam, e)

        self._assert_in_scope()

    async def ask(self, vraag: str) -> str:
        self._assert_in_scope()
        page = self._require_page()

        input_box = page.locator(self.selectors.input).first
        await input_box.wait_for(state="visible", timeout=15_000)
        await input_box.click()
        await input_box.fill(vraag)

        send = page.locator(self.selectors.send_button).first
        if await send.count() > 0:
            await send.click()
        else:
            await page.keyboard.press("Enter")

        answer = await self._wait_for_answer(page)
        self._assert_in_scope()

        delay = random.uniform(
            self.settings.ask_delay_seconds_min,
            self.settings.ask_delay_seconds_max,
        )
        await asyncio.sleep(delay)
        return answer

    async def _wait_for_answer(self, page: Page) -> str:
        deadline = asyncio.get_event_loop().time() + self.settings.ask_timeout_seconds
        stable_for = 0.0
        last_text = ""
        poll_interval = 0.5

        while asyncio.get_event_loop().time() < deadline:
            await asyncio.sleep(poll_interval)

            stop_visible = False
            stop = page.locator(self.selectors.stop_button).first
            if await stop.count() > 0:
                try:
                    stop_visible = await stop.is_visible()
                except Exception:
                    stop_visible = False

            assistants = page.locator(self.selectors.assistant_messages)
            count = await assistants.count()
            current = ""
            if count > 0:
                current = (await assistants.nth(count - 1).inner_text()).strip()

            if not stop_visible and current and current == last_text:
                stable_for += poll_interval
                if stable_for >= self.settings.answer_stable_seconds:
                    return current
            else:
                stable_for = 0.0
                last_text = current

        raise ChatTimeout(
            f"no stable answer within {self.settings.ask_timeout_seconds}s"
        )

    def _on_navigation(self, frame) -> None:
        if frame != self._page.main_frame if self._page else False:
            return
        url = frame.url
        if not self._url_in_scope(url):
            logger.error("navigation outside scope: %s", url)

    def _assert_in_scope(self) -> None:
        page = self._require_page()
        url = page.url
        if not self._url_in_scope(url):
            raise ScopeViolation(
                f"page is outside allowed chat scope: {url}. "
                f"Allowed path prefixes: {self.settings.allowed_url_patterns}"
            )

    def _url_in_scope(self, url: str) -> bool:
        try:
            parsed = urlparse(url)
        except ValueError:
            return False

        expected_host = urlparse(self.settings.cao_expert_url).netloc
        if parsed.netloc and parsed.netloc != expected_host:
            return False

        if parsed.path in ("", "/"):
            return True
        return any(
            parsed.path.startswith(prefix)
            for prefix in self.settings.allowed_url_patterns
        )

    def _require_page(self) -> Page:
        if not self._page:
            raise RuntimeError("client not started; call start() first")
        return self._page
