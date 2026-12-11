"""
Scrapes co-op job listings from the UVic LearningInMotion portal.

Portal: https://learninginmotion.uvic.ca
Job postings page: /myAccount/co-op/postings.htm

The search results are a table with columns:
  App Status | ID | Job Title | Organization | Division | Position Type

A two-pass strategy is used:
  Pass 1 — quick: collect all rows from the search results table (fast, no extra navigation)
  Pass 2 — detail: for each job the user approves, navigate to its detail page to get
            full description, salary, deadline, required documents, and application method
"""

import asyncio
import re
from dataclasses import dataclass, field
from typing import Optional
from playwright.async_api import Page, BrowserContext

from automation.browser import PORTAL_BASE

POSTINGS_URL = f"{PORTAL_BASE}/myAccount/co-op/postings.htm"


@dataclass
class ScrapedJob:
    portal_id: str
    title: str
    company: str
    division: str
    position_type: str
    location: str = ""
    pay: str = ""
    description: str = ""
    requirements: str = ""
    deadline: str = ""
    work_term: str = ""
    documents_required: str = ""  # e.g. "Cover Letter, Résumé, UVicTranscript"
    application_method: str = "portal"  # "portal" | "external"
    external_url: str = ""
    url: str = ""
    already_applied: bool = False


async def scrape_jobs(context: BrowserContext) -> list[ScrapedJob]:
    """
    Two-pass scrape:
      Pass 1 — parse all rows from the search results table (fast).
      Pass 2 — fetch detail page for every job (description, pay, deadline, etc.).
    """
    page = await context.new_page()
    jobs: list[ScrapedJob] = []

    try:
        await page.goto(POSTINGS_URL, wait_until="networkidle", timeout=30000)
        await page.wait_for_timeout(1500)

        search_btn = await page.query_selector("button:has-text('Search'), input[value='Search']")
        if search_btn:
            await search_btn.click()
            await page.wait_for_load_state("networkidle")
            await page.wait_for_timeout(1500)

        jobs = await _parse_results_table(page)
    finally:
        await page.close()

    if not jobs:
        return jobs

    # Pass 2: fetch details for all jobs with up to 3 concurrent requests
    semaphore = asyncio.Semaphore(3)

    async def fetch_detail(job: ScrapedJob) -> ScrapedJob:
        async with semaphore:
            return await scrape_job_detail(context, job)

    jobs = await asyncio.gather(*[fetch_detail(j) for j in jobs])
    return list(jobs)


async def _parse_results_table(page: Page) -> list[ScrapedJob]:
    """Parse all rows from the search results table, handling pagination."""
    jobs: list[ScrapedJob] = []

    while True:
        await page.wait_for_load_state("networkidle")

        # Each job row — LearningInMotion renders a <table> with one row per posting
        rows = await page.query_selector_all("table tr:not(:first-child)")

        for row in rows:
            try:
                job = await _parse_row(row, page)
                if job:
                    jobs.append(job)
            except Exception as e:
                print(f"[scraper] Row parse error: {e}")

        # Pagination — look for a Next button/link
        next_btn = await page.query_selector("a:has-text('Next >'), a:has-text('Next'), .next-page")
        if not next_btn:
            break
        await next_btn.click()
        await page.wait_for_load_state("networkidle")
        await asyncio.sleep(1)

    return jobs


async def _parse_row(row, page: Page) -> Optional[ScrapedJob]:
    cells = await row.query_selector_all("td")
    if len(cells) < 4:
        return None

    # Column order: App Status | ID | Job Title | Organization | Division | Position Type
    # (ID column may be first or second depending on portal config)
    texts = [((await c.inner_text()).strip()) for c in cells]

    # Find the numeric job ID cell
    portal_id = ""
    id_col = -1
    for i, t in enumerate(texts):
        if re.match(r"^\d{5,7}$", t):
            portal_id = t
            id_col = i
            break

    if not portal_id:
        return None

    # Title link — the cell after the ID cell
    title = ""
    title_link_href = ""
    if id_col + 1 < len(cells):
        a = await cells[id_col + 1].query_selector("a")
        if a:
            title = (await a.inner_text()).strip()
            title_link_href = await a.get_attribute("href") or ""

    # Remaining columns
    org = texts[id_col + 2] if id_col + 2 < len(texts) else ""
    division = texts[id_col + 3] if id_col + 3 < len(texts) else ""
    position_type = texts[id_col + 4] if id_col + 4 < len(texts) else ""
    app_status_text = texts[0] if id_col > 0 else ""

    already_applied = "submitted" in app_status_text.lower() or "applied" in app_status_text.lower()

    # Build the job detail URL — LearningInMotion uses a query param or hash
    # Try to extract from href, fallback to constructing from portal_id
    detail_url = _build_detail_url(title_link_href, portal_id)

    return ScrapedJob(
        portal_id=portal_id,
        title=title,
        company=org,
        division=division,
        position_type=position_type,
        url=detail_url,
        already_applied=already_applied,
    )


async def scrape_job_detail(context: BrowserContext, job: ScrapedJob) -> ScrapedJob:
    """
    Pass 2: navigate to the job detail page and fill in the remaining fields.
    Returns an updated copy of the job.
    """
    if not job.url:
        return job

    page = await context.new_page()
    try:
        await page.goto(job.url, wait_until="networkidle", timeout=20000)
        await page.wait_for_timeout(1000)

        async def cell_text(label: str) -> str:
            """Find a table cell that follows a header cell containing label."""
            el = await page.query_selector(
                f"td:has-text('{label}') + td, "
                f"th:has-text('{label}') + td"
            )
            return (await el.inner_text()).strip() if el else ""

        job.pay = await cell_text("Salary/Wage")
        job.location = await cell_text("Job Location")
        job.work_term = await cell_text("Type of work term")
        job.deadline = await cell_text("Application Deadline")
        job.documents_required = await cell_text("Application documents required")

        # Job description
        desc_el = await page.query_selector("td:has-text('Job Description:') + td")
        if desc_el:
            job.description = (await desc_el.inner_text()).strip()

        # Qualifications
        qual_el = await page.query_selector("td:has-text('Qualifications:') + td")
        if qual_el:
            job.requirements = (await qual_el.inner_text()).strip()

        # Application method: external or portal-native
        method_el = await page.query_selector("td:has-text('Application Method') + td")
        if method_el:
            method_text = (await method_el.inner_text()).strip()
            links = await method_el.query_selector_all("a[href]")
            if links:
                job.application_method = "external"
                job.external_url = await links[0].get_attribute("href") or ""
            elif "external" in method_text.lower():
                job.application_method = "external"
            else:
                job.application_method = "portal"

    except Exception as e:
        print(f"[scraper] Detail error for {job.portal_id}: {e}")
    finally:
        await page.close()

    return job


def _build_detail_url(href: str, portal_id: str) -> str:
    """
    Construct the job detail URL from the href found in the results table.
    LearningInMotion typically uses a URL like:
      /myAccount/co-op/postings.htm?posting_id=262308
    or opens via JavaScript — in that case we fall back to constructing it.
    """
    if not href or href.startswith("javascript"):
        return f"{PORTAL_BASE}/myAccount/co-op/postings.htm?posting_id={portal_id}"
    if href.startswith("http"):
        return href
    return f"{PORTAL_BASE}/{href.lstrip('/')}"
