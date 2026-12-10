import json
import shutil
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from database import get_db, Profile

router = APIRouter(prefix="/api/profile", tags=["profile"])

UPLOADS_DIR = Path("data/uploads")


class ProfileIn(BaseModel):
    full_name: str
    email: str
    program: str = "Computer Science (BSc)"
    year: str
    skills: list[str]
    summary: str
    raw_resume_text: str
    uvic_username: str


class ProfileOut(BaseModel):
    id: int
    full_name: str
    email: str
    program: str
    year: str
    skills: list[str]
    summary: str
    raw_resume_text: str
    uvic_username: str
    resume_filename: str | None
    transcript_filename: str | None

    model_config = {"from_attributes": True}

    @field_validator("skills", mode="before")
    @classmethod
    def parse_skills(cls, v: object) -> list[str]:
        if isinstance(v, str):
            return _skills_to_list(v)
        return v if isinstance(v, list) else []


def _skills_to_list(skills_json: str | None) -> list[str]:
    if not skills_json:
        return []
    try:
        return json.loads(skills_json)
    except Exception:
        return [s.strip() for s in skills_json.split(",") if s.strip()]


@router.get("", response_model=ProfileOut | None)
def get_profile(db: Session = Depends(get_db)):
    profile = db.query(Profile).first()
    if not profile:
        return None
    return ProfileOut.model_validate(profile)


@router.post("", response_model=ProfileOut)
def save_profile(data: ProfileIn, db: Session = Depends(get_db)):
    profile = db.query(Profile).first()
    skills_json = json.dumps(data.skills)

    if profile:
        for field, val in data.model_dump().items():
            if field == "skills":
                profile.skills = skills_json
            else:
                setattr(profile, field, val)
    else:
        profile = Profile(
            **{k: v for k, v in data.model_dump().items() if k != "skills"},
            skills=skills_json,
        )
        db.add(profile)

    db.commit()
    db.refresh(profile)
    return ProfileOut.model_validate(profile)


@router.post("/resume")
async def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db)):
    profile = db.query(Profile).first()
    if not profile:
        raise HTTPException(status_code=400, detail="Save your profile before uploading files.")
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    dest = UPLOADS_DIR / f"resume_{file.filename}"
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    profile.resume_filename = str(dest)
    db.commit()
    return {"filename": str(dest)}


@router.post("/transcript")
async def upload_transcript(file: UploadFile = File(...), db: Session = Depends(get_db)):
    profile = db.query(Profile).first()
    if not profile:
        raise HTTPException(status_code=400, detail="Save your profile before uploading files.")
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    dest = UPLOADS_DIR / f"transcript_{file.filename}"
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    profile.transcript_filename = str(dest)
    db.commit()
    return {"filename": str(dest)}
