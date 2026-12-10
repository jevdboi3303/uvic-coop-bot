from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import os

DATABASE_URL = "sqlite:///./data/coop.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Profile(Base):
    __tablename__ = "profiles"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String, nullable=False)
    email = Column(String, nullable=False)
    program = Column(String, default="Computer Science (BSc)")
    year = Column(String)
    skills = Column(Text)  # JSON array stored as text
    summary = Column(Text)
    raw_resume_text = Column(Text)
    resume_filename = Column(String)
    transcript_filename = Column(String)
    uvic_username = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    portal_id = Column(String, unique=True, index=True)
    title = Column(String)
    company = Column(String)
    location = Column(String)
    pay = Column(String)
    description = Column(Text)
    requirements = Column(Text)
    deadline = Column(String)
    work_term = Column(String)
    url = Column(String)
    division = Column(String)
    position_type = Column(String)
    documents_required = Column(String)
    # "portal" (native apply modal) | "external" (links to external ATS)
    application_method = Column(String, default="portal")
    external_url = Column(String)
    # pending | approved | rejected | applied | error
    status = Column(String, default="pending")
    scraped_at = Column(DateTime, default=datetime.utcnow)


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer)
    portal_job_id = Column(String)
    cover_letter_filename = Column(String)
    documents_folder = Column(String)   # absolute path to the packaged folder
    # queued | generating | ready | failed
    status = Column(String, default="queued")
    error_message = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    os.makedirs("data", exist_ok=True)
    Base.metadata.create_all(bind=engine)
