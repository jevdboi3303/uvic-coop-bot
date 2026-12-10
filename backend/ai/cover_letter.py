"""
Generates tailored cover letters via Ollama and saves them as PDFs.
"""

import asyncio
import httpx
from pathlib import Path

from ai.pdf_utils import build_cover_letter_pdf

OLLAMA_BASE = "http://localhost:11434"
DEFAULT_MODEL = "llama3.2:3b"
OUTPUTS_DIR = Path("data/uploads")


def _build_prompt(profile: dict, job: dict) -> str:
    skills = profile.get("skills", "")
    if isinstance(skills, list):
        skills = ", ".join(skills)

    return f"""You are writing a professional co-op application cover letter for a university student.
Use the student's ACTUAL information below — do not invent or guess any details.

STUDENT:
Name: {profile.get('full_name', '')}
Email: {profile.get('email', '')}
Program: {profile.get('program', '')} — Year {profile.get('year', '')}
Skills: {skills}
Summary: {profile.get('summary', '')}
Resume/Experience:
{profile.get('raw_resume_text', '')[:2000]}

JOB:
Title: {job.get('title', '')}
Company: {job.get('company', '')}
Location: {job.get('location', '')}
Work Term: {job.get('work_term', '')}
Description: {job.get('description', '')[:1500]}
Requirements: {job.get('requirements', '')[:800]}

Write a professional cover letter (3–4 paragraphs, 250–350 words).
Rules:
- Open with "Dear Hiring Manager,"
- Paragraph 1: introduce yourself, name the exact role and company, state your program and year
- Paragraph 2–3: connect 2–3 specific skills/experiences from the resume to the job requirements; cite real details from the resume, not generic statements
- Final paragraph: express genuine enthusiasm for the company and role, request an interview
- Close with "Sincerely," followed by the student's full name
- Use the student's actual name, program, and experiences — no placeholders like [Your Name] or [Company]
- Do NOT include a date, address block, or any text outside the letter itself
Output ONLY the letter."""


async def generate_cover_letter(profile: dict, job: dict, model: str = DEFAULT_MODEL) -> str:
    prompt = _build_prompt(profile, job)
    async with httpx.AsyncClient(timeout=180.0) as client:
        r = await client.post(
            f"{OLLAMA_BASE}/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
        )
        r.raise_for_status()
        return r.json().get("response", "").strip()


async def generate_and_save_pdf(
    profile: dict, job: dict, job_id: int, model: str = DEFAULT_MODEL
) -> str:
    text = await generate_cover_letter(profile, job, model)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUTS_DIR / f"cover_letter_job_{job_id}.pdf"
    await asyncio.to_thread(build_cover_letter_pdf, text, profile, output_path)
    return str(output_path)


async def list_ollama_models() -> list[str]:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(f"{OLLAMA_BASE}/api/tags")
            r.raise_for_status()
            return [m["name"] for m in r.json().get("models", [])]
    except Exception:
        return []
