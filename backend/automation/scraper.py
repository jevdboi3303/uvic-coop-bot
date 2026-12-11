"""
Scrapes co-op job listings from the UVic LearningInMotion portal.

Strategy:
  - Playwright is used ONLY to wait for the user to sign in (SSO + Duo).
  - After login, session cookies are extracted from the browser.
  - All actual scraping is done via httpx (plain HTTP) using those cookies.
    This avoids any browser-automation detection on the portal side.
"""

import asyncio
import re
from dataclasses import dataclass, field
from typing import Optional

import httpx
from bs4 import BeautifulSoup
from playwright.async_api import BrowserContext

from automation.browser import PORTAL_BASE, get_session_cookies

POSTINGS_URL = f"{PORTAL_BASE}/myAccount/co-op/postings.htm"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/129.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-CA,en;q=0.9",
    "Referer": POSTINGS_URL,
}


@dataclass
class ScrapedJob:
    portal_id: str
    title: str
    company: str
    division: str = ""
    position_type: str = ""
    location: str = ""
    pay: str = ""
    description: str = ""
    requirements: str = ""
    deadline: str = ""
    work_term: str = ""
    documents_required: str = ""
    application_method: str = "portal"
    external_url: str = ""
    url: str = ""
    already_applied: bool = False


async def scrape_jobs(context: BrowserContext) -> list[ScrapedJob]:
    """
    Extract session cookies from the authenticated browser, then scrape
    all job postings via httpx (no browser automation during scraping).
    """
    cookies = await get_session_cookies()
    if not cookies:
        raise RuntimeError("No session cookies found — make sure you are logged in.")

    async with httpx.AsyncClient(
        cookies=cookies,
        headers=HEADERS,
        follow_redirects=True,
        timeout=30.0,
    ) as client:
        jobs = await _scrape_all_pages(client)

        # Fetch detail pages concurrently (up to 3 at a time)
        semaphore = asyncio.Semaphore(3)

        async def fetch_detail(job: ScrapedJob) -> ScrapedJob:
            async with semaphore:
                await asyncio.sleep(0.3)  # polite delay
                return await _scrape_detail(client, job)

        jobs = list(await asyncio.gather(*[fetch_detail(j) for j in jobs]))

    return jobs


# ── Pass 1: results table ─────────────────────────────────────────────────────

async def _scrape_all_pages(client: httpx.AsyncClient) -> list[ScrapedJob]:
    """Submit blank search and collect all result pages."""
    # GET the search page first to pick up any hidden form fields / CSRF token
    r = await client.get(POSTINGS_URL)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    # Build POST form data from all hidden inputs on the search form
    form = soup.find("form")
    form_data: dict[str, str] = {}
    if form:
        for inp in form.find_all("input"):
            name = inp.get("name", "")
            val = inp.get("value", "")
            if name:
                form_data[name] = val

    # Submit blank search
    post_url = POSTINGS_URL
    if form and form.get("action"):
        action = form["action"]
        post_url = action if action.startswith("http") else f"{PORTAL_BASE}/{action.lstrip('/')}"

    r = await client.post(post_url, data=form_data)
    r.raise_for_status()

    jobs: list[ScrapedJob] = []
    while True:
        soup = BeautifulSoup(r.text, "html.parser")
        jobs.extend(_parse_results_table(soup))

        next_url = _find_next_page(soup)
        if not next_url:
            break
        await asyncio.sleep(0.5)
        r = await client.get(next_url)
        r.raise_for_status()

    return jobs


def _parse_results_table(soup: BeautifulSoup) -> list[ScrapedJob]:
    jobs: list[ScrapedJob] = []
    table = soup.find("table")
    if not table:
        return jobs

    rows = table.find_all("tr")[1:]  # skip header
    for row in rows:
        job = _parse_row(row)
        if job:
            jobs.append(job)
    return jobs


def _parse_row(row) -> Optional[ScrapedJob]:
    cells = row.find_all("td")
    if len(cells) < 4:
        return None

    texts = [c.get_text(strip=True) for c in cells]

    # Find numeric job ID column
    portal_id = ""
    id_col = -1
    for i, t in enumerate(texts):
        if re.match(r"^\d{5,7}$", t):
            portal_id = t
            id_col = i
            break

    if not portal_id:
        return None

    # Title + link
    title = ""
    detail_url = ""
    if id_col + 1 < len(cells):
        a = cells[id_col + 1].find("a")
        if a:
            title = a.get_text(strip=True)
            href = a.get("href", "")
            detail_url = _build_detail_url(href, portal_id)

    org       = texts[id_col + 2] if id_col + 2 < len(texts) else ""
    division  = texts[id_col + 3] if id_col + 3 < len(texts) else ""
    pos_type  = texts[id_col + 4] if id_col + 4 < len(texts) else ""
    app_status = texts[0] if id_col > 0 else ""
    already_applied = any(w in app_status.lower() for w in ("submitted", "applied"))

    return ScrapedJob(
        portal_id=portal_id,
        title=title,
        company=org,
        division=division,
        position_type=pos_type,
        url=detail_url,
        already_applied=already_applied,
    )


def _find_next_page(soup: BeautifulSoup) -> Optional[str]:
    for a in soup.find_all("a"):
        text = a.get_text(strip=True)
        if text in ("Next >", "Next", "»"):
            href = a.get("href", "")
            if href and not href.startswith("javascript"):
                return href if href.startswith("http") else f"{PORTAL_BASE}/{href.lstrip('/')}"
    return None


# ── Pass 2: job detail page ───────────────────────────────────────────────────

async def _scrape_detail(client: httpx.AsyncClient, job: ScrapedJob) -> ScrapedJob:
    if not job.url:
        return job
    try:
        r = await client.get(job.url)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")

        def cell_after(label: str) -> str:
            """Return text of the <td> that follows a <td> containing label."""
            for td in soup.find_all("td"):
                if label.lower() in td.get_text().lower():
                    nxt = td.find_next_sibling("td")
                    if nxt:
                        return nxt.get_text(strip=True)
            return ""

        job.pay               = cell_after("Salary") or cell_after("Wage")
        job.location          = cell_after("Job Location") or cell_after("Location")
        job.work_term         = cell_after("Type of work term") or cell_after("Work Term")
        job.deadline          = cell_after("Application Deadline") or cell_after("Deadline")
        job.documents_required = cell_after("Application documents") or cell_after("Documents required")
        job.description       = cell_after("Job Description") or cell_after("Description")
        job.requirements      = cell_after("Qualifications") or cell_after("Requirements")

        # Application method
        method_td = None
        for td in soup.find_all("td"):
            if "application method" in td.get_text().lower():
                method_td = td.find_next_sibling("td")
                break
        if method_td:
            links = method_td.find_all("a", href=True)
            if links:
                job.application_method = "external"
                job.external_url = links[0]["href"]
            elif "external" in method_td.get_text().lower():
                job.application_method = "external"

    except Exception as e:
        print(f"[scraper] Detail error for {job.portal_id}: {e}")

    return job


def _build_detail_url(href: str, portal_id: str) -> str:
    if not href or href.startswith("javascript"):
        return f"{PORTAL_BASE}/myAccount/co-op/postings.htm?posting_id={portal_id}"
    if href.startswith("http"):
        return href
    return f"{PORTAL_BASE}/{href.lstrip('/')}"
