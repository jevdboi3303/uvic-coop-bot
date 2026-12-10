"""
Applications router.

Flow: for each approved job, generate a cover letter via Ollama then package
all required documents into data/applications/{id}_{company}/. No browser
automation — the user applies manually using the prepared files.
"""

import asyncio
import subprocess
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db, Job, Application, Profile
from automation.applicator import package_documents
from ai.cover_letter import generate_and_save_pdf as generate_cover_letter_pdf
from ai.resume import generate_and_save_pdf as generate_resume_pdf

router = APIRouter(prefix="/api/applications", tags=["applications"])

_gen_status = {"running": False, "message": "", "current_job": "", "done": 0, "total": 0}


class ApplicationOut(BaseModel):
    id: int
    job_id: int
    portal_job_id: str
    cover_letter_filename: str | None
    documents_folder: str | None
    status: str
    error_message: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class GenerateCLRequest(BaseModel):
    job_id: int
    model: str = "llama3.2:3b"


@router.get("", response_model=list[ApplicationOut])
def list_applications(db: Session = Depends(get_db)):
    return db.query(Application).order_by(Application.created_at.desc()).all()


@router.get("/generate/status")
def generate_status():
    return _gen_status


@router.post("/generate-all")
async def generate_all_approved(
    background_tasks: BackgroundTasks,
    model: str = "llama3.2:3b",
    db: Session = Depends(get_db),
):
    if _gen_status["running"]:
        return {"message": "Generation already in progress"}
    background_tasks.add_task(_run_generation, db, model)
    return {"message": "Document generation started for all approved jobs"}


@router.post("/generate-one")
async def generate_one(req: GenerateCLRequest, db: Session = Depends(get_db)):
    """Generate documents for a single job immediately (synchronous for small tasks)."""
    job = db.query(Job).filter(Job.id == req.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    profile = db.query(Profile).first()
    if not profile:
        raise HTTPException(status_code=400, detail="Profile not set up")

    app = db.query(Application).filter(Application.job_id == req.job_id).first()
    if not app:
        app = Application(job_id=job.id, portal_job_id=job.portal_id, status="generating")
        db.add(app)
        db.commit()
        db.refresh(app)

    try:
        cl_path, folder = await _generate_for_job(job, profile, req.model)
        app.cover_letter_filename = cl_path
        app.documents_folder = folder
        app.status = "ready"
        app.error_message = None
    except Exception as e:
        app.status = "failed"
        app.error_message = str(e)

    db.commit()
    db.refresh(app)
    return ApplicationOut.model_validate(app)


@router.post("/{app_id}/open-folder")
def open_folder(app_id: int, db: Session = Depends(get_db)):
    """Open the documents folder in Finder (macOS)."""
    app = db.query(Application).filter(Application.id == app_id).first()
    if not app or not app.documents_folder:
        raise HTTPException(status_code=404, detail="No folder for this application")
    subprocess.Popen(["open", app.documents_folder])
    return {"message": f"Opened {app.documents_folder}"}


@router.delete("/{app_id}")
def delete_application(app_id: int, db: Session = Depends(get_db)):
    app = db.query(Application).filter(Application.id == app_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(app)
    db.commit()
    return {"message": "Deleted"}


async def _run_generation(db: Session, model: str):
    _gen_status["running"] = True
    _gen_status["done"] = 0

    try:
        approved = db.query(Job).filter(Job.status == "approved").all()
        profile = db.query(Profile).first()

        if not profile:
            _gen_status["message"] = "No profile found — set up your profile first"
            return
        if not approved:
            _gen_status["message"] = "No approved jobs to generate documents for"
            return

        _gen_status["total"] = len(approved)
        _gen_status["message"] = f"Generating documents for {len(approved)} jobs..."

        for job in approved:
            _gen_status["current_job"] = f"{job.title} @ {job.company}"
            _gen_status["message"] = f"Writing cover letter for {job.title}..."

            # Reuse existing application record if already generated
            app = db.query(Application).filter(Application.job_id == job.id).first()
            if not app:
                app = Application(job_id=job.id, portal_job_id=job.portal_id, status="generating")
                db.add(app)
                db.commit()
                db.refresh(app)
            elif app.status == "ready":
                _gen_status["done"] += 1
                continue  # already done, skip

            app.status = "generating"
            db.commit()

            try:
                cl_path, folder = await _generate_for_job(job, profile, model)
                app.cover_letter_filename = cl_path
                app.documents_folder = folder
                app.status = "ready"
                app.error_message = None
            except Exception as e:
                app.status = "failed"
                app.error_message = str(e)
                _gen_status["message"] = f"Failed on {job.title}: {e}"

            db.commit()
            _gen_status["done"] += 1

        ready = sum(1 for a in db.query(Application).all() if a.status == "ready")
        _gen_status["message"] = f"Done — {ready} document packages ready in data/applications/"

    except Exception as e:
        _gen_status["message"] = f"Error: {str(e)}"
    finally:
        _gen_status["running"] = False
        _gen_status["current_job"] = ""


async def _generate_for_job(job: Job, profile: Profile, model: str) -> tuple[str, str]:
    """Generate cover letter and package all docs. Returns (cl_path, folder_path)."""
    profile_dict = {
        "full_name": profile.full_name,
        "program": profile.program,
        "year": profile.year,
        "skills": profile.skills,
        "summary": profile.summary,
        "raw_resume_text": profile.raw_resume_text or "",
    }
    job_dict = {
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "work_term": job.work_term,
        "description": job.description,
        "requirements": job.requirements,
    }

    cl_path, res_path = await asyncio.gather(
        generate_cover_letter_pdf(profile_dict, job_dict, job.id, model),
        generate_resume_pdf(profile_dict, job_dict, job.id, model),
    )

    result = package_documents(
        portal_id=job.portal_id,
        title=job.title,
        company=job.company,
        deadline=job.deadline or "",
        url=job.url or "",
        documents_required=job.documents_required or "Cover Letter, Résumé, Transcript",
        application_method=job.application_method or "portal",
        external_url=job.external_url or "",
        cover_letter_path=cl_path,
        resume_path=res_path,
        transcript_path=profile.transcript_filename,
    )

    if not result.success:
        raise RuntimeError(result.message)

    return cl_path, result.folder
