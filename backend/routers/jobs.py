import asyncio
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.orm import Session
from datetime import datetime

from database import get_db, Job, Profile
from automation import browser as browser_mod
from automation.scraper import scrape_jobs, ScrapedJob

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

_scrape_lock = asyncio.Lock()
_scrape_status = {"running": False, "message": "", "count": 0}


class JobOut(BaseModel):
    id: int
    portal_id: str
    title: str
    company: str
    location: str
    pay: str
    description: str
    requirements: str
    deadline: str
    work_term: str
    url: str
    status: str
    scraped_at: datetime

    model_config = {"from_attributes": True}


class JobStatusUpdate(BaseModel):
    status: str  # approved | rejected


@router.get("", response_model=list[JobOut])
def list_jobs(status: str | None = None, db: Session = Depends(get_db)):
    q = db.query(Job)
    if status:
        q = q.filter(Job.status == status)
    return q.order_by(Job.scraped_at.desc()).all()


@router.get("/scrape/status")
def scrape_status():
    return _scrape_status


@router.post("/scrape")
async def trigger_scrape(background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    if _scrape_status["running"]:
        return {"message": "Scrape already in progress"}
    background_tasks.add_task(_run_scrape, db)
    return {"message": "Scrape started"}


async def _run_scrape(db: Session):
    _scrape_status["running"] = True
    _scrape_status["message"] = "Opening browser..."
    _scrape_status["count"] = 0

    try:
        context, login_page = await browser_mod.open_browser()
        _scrape_status["message"] = "Browser open — please sign in to the portal (UVic SSO + Duo)..."
        success = await browser_mod.wait_for_login(login_page)
        if not success:
            _scrape_status["message"] = "Login timed out after 5 minutes"
            return

        _scrape_status["message"] = "Scraping jobs (this takes a minute — fetching full details for each posting)..."
        scraped: list[ScrapedJob] = await scrape_jobs(context)

        new_count = 0
        for s in scraped:
            existing = db.query(Job).filter(Job.portal_id == s.portal_id).first()
            if not existing:
                job = Job(
                    portal_id=s.portal_id,
                    title=s.title,
                    company=s.company,
                    division=s.division,
                    position_type=s.position_type,
                    location=s.location,
                    pay=s.pay,
                    description=s.description,
                    requirements=s.requirements,
                    deadline=s.deadline,
                    work_term=s.work_term,
                    documents_required=s.documents_required,
                    application_method=s.application_method,
                    external_url=s.external_url,
                    url=s.url,
                    # Mark already-applied jobs so they don't show as pending
                    status="applied" if s.already_applied else "pending",
                )
                db.add(job)
                new_count += 1

        db.commit()
        _scrape_status["count"] = new_count
        _scrape_status["message"] = f"Done — {new_count} new jobs found"

    except Exception as e:
        _scrape_status["message"] = f"Error: {str(e)}"
    finally:
        _scrape_status["running"] = False
        await browser_mod.close_browser()


@router.patch("/{job_id}", response_model=JobOut)
def update_job_status(job_id: int, update: JobStatusUpdate, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if update.status not in ("approved", "rejected", "pending"):
        raise HTTPException(status_code=400, detail="Invalid status")
    job.status = update.status
    db.commit()
    db.refresh(job)
    return job


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job
