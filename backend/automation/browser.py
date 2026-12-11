"""
Manages a headed Playwright browser for the UVic Co-op portal (LearningInMotion).

Login strategy: connects to the user's existing Chrome via CDP (remote debugging
on port 9222) so UVic SSO sees a real browser. The user signs in manually.

To enable CDP, quit Chrome fully then run:
  open -na "Google Chrome" --args --remote-debugging-port=9222
"""

import asyncio
from playwright.async_api import async_playwright, BrowserContext, Page

PORTAL_BASE = "https://learninginmotion.uvic.ca"
PORTAL_LOGIN = f"{PORTAL_BASE}/myAccount/dashboard.htm"
DASHBOARD_PATH = "/myAccount/"
CDP_URL = "http://localhost:9222"
DIA_EXECUTABLE = "/Applications/Dia.app/Contents/MacOS/Dia"

_playwright_instance = None
_browser = None
_context: BrowserContext | None = None
_cdp_connected = False


def is_authenticated(url: str) -> bool:
    return DASHBOARD_PATH in url and "login" not in url.lower()


async def open_browser() -> tuple[BrowserContext, Page]:
    """
    Connects to the user's Chrome via CDP (port 9222) and opens a new tab.
    Returns (context, page) ready for the user to sign in.
    """
    global _playwright_instance, _browser, _context, _cdp_connected

    _playwright_instance = await async_playwright().start()

    try:
        _browser = await _playwright_instance.chromium.connect_over_cdp(CDP_URL)
        _cdp_connected = True
        # Use the first existing context (the user's real Chrome session)
        if _browser.contexts:
            _context = _browser.contexts[0]
        else:
            _context = await _browser.new_context()
    except Exception as e:
        raise RuntimeError(
            "Could not connect to Dia on port 9222. "
            "Please quit Dia (Cmd+Q) then relaunch it with:\n"
            f"  '{DIA_EXECUTABLE}' --remote-debugging-port=9222"
        ) from e

    page = await _context.new_page()
    await page.goto(PORTAL_LOGIN, wait_until="domcontentloaded", timeout=30000)
    # Bring the new tab to the front
    await page.bring_to_front()
    return _context, page


async def wait_for_login(page: Page, timeout_seconds: int = 300) -> bool:
    """
    Blocks until the user finishes UVic SSO + Duo MFA and lands on the portal.
    Returns True when authenticated, False on timeout.
    """
    start = asyncio.get_event_loop().time()
    while asyncio.get_event_loop().time() - start < timeout_seconds:
        if is_authenticated(page.url):
            return True
        await asyncio.sleep(2)
    return False


async def get_session_cookies() -> dict[str, str]:
    """Extract portal session cookies after login — used for httpx scraping."""
    if _context is None:
        return {}
    cookies = await _context.cookies([PORTAL_BASE])
    return {c["name"]: c["value"] for c in cookies}


async def new_page() -> Page:
    if _context is None:
        raise RuntimeError("No browser context. Call open_browser() first.")
    return await _context.new_page()


async def close_browser():
    global _playwright_instance, _browser, _context, _cdp_connected
    _context = None
    if _browser:
        # CDP: disconnect without closing the user's Chrome
        try:
            await _browser.close()
        except Exception:
            pass
        _browser = None
    if _playwright_instance:
        await _playwright_instance.stop()
        _playwright_instance = None
    _cdp_connected = False
