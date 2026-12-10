"""
Generates tailored resumes via Ollama and saves them as PDFs.
"""

import asyncio
import httpx
from pathlib import Path

from ai.pdf_utils import build_resume_pdf

OLLAMA_BASE = "http://localhost:11434"
DEFAULT_MODEL = "llama3.2:3b"
OUTPUTS_DIR = Path("data/uploads")


def _build_prompt(profile: dict, job: dict) -> str:
    skills = profile.get("skills", "")
    if isinstance(skills, list):
        skills = ", ".join(skills)

    return f"""You are tailoring a resume for a co-op job application.
Use ONLY the student's actual information — do not invent experience, skills, or dates.

STUDENT:
Name: {profile.get('full_name', '')}
Program: {profile.get('program', '')} — Year {profile.get('year', '')}
Skills: {skills}
Summary: {profile.get('summary', '')}
Raw resume/experience content:
{profile.get('raw_resume_text', '')[:3000]}

TARGET JOB:
Title: {job.get('title', '')}
Company: {job.get('company', '')}
Description: {job.get('description', '')[:1500]}
Requirements: {job.get('requirements', '')[:800]}

Output EXACTLY this structure with these markers (no extra text):

##SUMMARY##
2–3 sentences. Mention the student's program, year, and 2 skills most relevant to this job. Tailor it to {job.get('company', 'the company')}.

##SKILLS##
Reorder the student's skills so the most relevant to this job come first. Comma-separated. Only include skills from the student's actual list above.

##EXPERIENCE##
Reformat each job/project from the raw resume content as:
Job Title | Company or Project Name | Date Range
• Bullet point starting with an action verb, specific and relevant to the target job
• Another bullet point
(one blank line between entries)
Only use real experience from the raw resume — do not invent anything."""


def _parse_sections(raw: str) -> dict:
    sections: dict[str, str] = {"summary": "", "skills": "", "experience": ""}
    current: str | None = None
    buf: list[str] = []

    for line in raw.split("\n"):
        marker = line.strip()
        if marker in ("##SUMMARY##", "##SKILLS##", "##EXPERIENCE##"):
            if current is not None:
                sections[current] = "\n".join(buf).strip()
            current = marker.strip("#").lower()
            buf = []
        elif current is not None:
            buf.append(line)

    if current is not None:
        sections[current] = "\n".join(buf).strip()

    return sections


async def generate_and_save_pdf(
    profile: dict, job: dict, job_id: int, model: str = DEFAULT_MODEL
) -> str:
    prompt = _build_prompt(profile, job)

    async with httpx.AsyncClient(timeout=180.0) as client:
        r = await client.post(
            f"{OLLAMA_BASE}/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
        )
        r.raise_for_status()
        raw = r.json().get("response", "").strip()

    sections = _parse_sections(raw)

    # Fall back to profile skills if LLM didn't output the section
    if not sections["skills"]:
        skills = profile.get("skills", "")
        sections["skills"] = ", ".join(skills) if isinstance(skills, list) else skills

    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUTS_DIR / f"resume_job_{job_id}.pdf"
    await asyncio.to_thread(build_resume_pdf, sections, profile, output_path)
    return str(output_path)
