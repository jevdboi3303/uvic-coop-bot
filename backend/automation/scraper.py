"""
Scrapes co-op job listings from the UVic LearningInMotion portal.

Strategy:
  - Playwright is used ONLY to wait for the user to sign in.
  - After login, all HTTP requests are made via the browser's own fetch() API
    (injected as JavaScript into the existing authenticated tab).
  - This uses Dia's real network stack / TLS fingerprint so Cloudflare cannot
    distinguish it from normal browsing. No new tabs are opened.
"""

import asyncio
import re
from dataclasses import dataclass
from typing import Optional

from bs4 import BeautifulSoup
from playwright.async_api import Page

from automation.browser import PORTAL_BASE

POSTINGS_URL = f"{PORTAL_BASE}/myAccount/co-op/postings.htm"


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


# ── Browser fetch helpers ─────────────────────────────────────────────────────

async def _fetch(page: Page, url: str) -> str:
    """GET a URL using the browser's fetch — inherits session cookies and TLS fingerprint."""
    return await page.evaluate("""async (url) => {
        const r = await fetch(url, { credentials: 'include' });
        return await r.text();
    }""", url)


async def _post(page: Page, url: str, form_data: dict) -> str:
    """POST form data using the browser's fetch."""
    return await page.evaluate("""async ([url, data]) => {
        const body = new URLSearchParams(data);
        const r = await fetch(url, {
            method: 'POST',
            credentials: 'include',
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
            body: body.toString()
        });
        return await r.text();
    }""", [url, form_data])


# ── Main entry point ──────────────────────────────────────────────────────────

async def scrape_jobs(page: Page) -> list[ScrapedJob]:
    """
    Scrape all job postings using the authenticated browser tab.
    Pass 1: collect all rows via search results (browser fetch).
    Pass 2: fetch detail page for each job (concurrent, browser fetch).
    """
    jobs = await _scrape_all_pages(page)

    semaphore = asyncio.Semaphore(3)

    async def fetch_detail(job: ScrapedJob) -> ScrapedJob:
        async with semaphore:
            await asyncio.sleep(0.3)
            return await _scrape_detail(page, job)

    return list(await asyncio.gather(*[fetch_detail(j) for j in jobs]))


# ── Pass 1: results table ─────────────────────────────────────────────────────

async def _scrape_all_pages(page: Page) -> list[ScrapedJob]:
    # GET search page to pick up hidden fields / CSRF tokens
    html = await _fetch(page, POSTINGS_URL)
    soup = BeautifulSoup(html, "html.parser")

    form = soup.find("form")
    form_data: dict[str, str] = {}
    post_url = POSTINGS_URL

    if form:
        for inp in form.find_all("input"):
            name = inp.get("name", "")
            val  = inp.get("value", "")
            if name:
                form_data[name] = val
        action = form.get("action", "")
        if action and not action.startswith("javascript"):
            post_url = (
                action if action.startswith("http")
                else f"{PORTAL_BASE}/{action.lstrip('/')}"
            )

    html = await _post(page, post_url, form_data)

    jobs: list[ScrapedJob] = []
    while True:
        soup = BeautifulSoup(html, "html.parser")
        jobs.extend(_parse_results_table(soup))

        next_url = _find_next_page(soup)
        if not next_url:
            break
        await asyncio.sleep(0.5)
        html = await _fetch(page, next_url)

    return jobs


def _parse_results_table(soup: BeautifulSoup) -> list[ScrapedJob]:
    table = soup.find("table")
    if not table:
        return []
    jobs = []
    for row in table.find_all("tr")[1:]:
        job = _parse_row(row)
        if job:
            jobs.append(job)
    return jobs


def _parse_row(row) -> Optional[ScrapedJob]:
    cells = row.find_all("td")
    if len(cells) < 4:
        return None

    texts = [c.get_text(strip=True) for c in cells]

    portal_id = ""
    id_col = -1
    for i, t in enumerate(texts):
        if re.match(r"^\d{5,7}$", t):
            portal_id = t
            id_col = i
            break

    if not portal_id:
        return None

    title = ""
    detail_url = ""
    if id_col + 1 < len(cells):
        a = cells[id_col + 1].find("a")
        if a:
            title = a.get_text(strip=True)
            detail_url = _build_detail_url(a.get("href", ""), portal_id)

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
        if a.get_text(strip=True) in ("Next >", "Next", "»"):
            href = a.get("href", "")
            if href and not href.startswith("javascript"):
                return href if href.startswith("http") else f"{PORTAL_BASE}/{href.lstrip('/')}"
    return None


# ── Pass 2: job detail ────────────────────────────────────────────────────────

async def _scrape_detail(page: Page, job: ScrapedJob) -> ScrapedJob:
    if not job.url:
        return job
    try:
        html = await _fetch(page, job.url)
        soup = BeautifulSoup(html, "html.parser")

        def cell_after(label: str) -> str:
            for td in soup.find_all("td"):
                if label.lower() in td.get_text().lower():
                    nxt = td.find_next_sibling("td")
                    if nxt:
                        return nxt.get_text(strip=True)
            return ""

        job.pay                = cell_after("Salary") or cell_after("Wage")
        job.location           = cell_after("Job Location") or cell_after("Location")
        job.work_term          = cell_after("Type of work term") or cell_after("Work Term")
        job.deadline           = cell_after("Application Deadline") or cell_after("Deadline")
        job.documents_required = cell_after("Application documents") or cell_after("Documents required")
        job.description        = cell_after("Job Description") or cell_after("Description")
        job.requirements       = cell_after("Qualifications") or cell_after("Requirements")

        for td in soup.find_all("td"):
            if "application method" in td.get_text().lower():
                nxt = td.find_next_sibling("td")
                if nxt:
                    links = nxt.find_all("a", href=True)
                    if links:
                        job.application_method = "external"
                        job.external_url = links[0]["href"]
                    elif "external" in nxt.get_text().lower():
                        job.application_method = "external"
                break

    except Exception as e:
        print(f"[scraper] Detail error for {job.portal_id}: {e}")

    return job


def _build_detail_url(href: str, portal_id: str) -> str:
    if not href or href.startswith("javascript"):
        return f"{PORTAL_BASE}/myAccount/co-op/postings.htm?posting_id={portal_id}"
    if href.startswith("http"):
        return href
    return f"{PORTAL_BASE}/{href.lstrip('/')}"
