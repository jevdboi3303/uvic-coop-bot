"""
Shared PDF building utilities for cover letters and resumes.
Uses reportlab for professional-quality output.
"""

from datetime import datetime
from pathlib import Path


def build_cover_letter_pdf(text: str, profile: dict, output_path: Path) -> None:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.lib.colors import HexColor
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

    BLUE = HexColor("#003366")
    GRAY = HexColor("#555555")

    doc = SimpleDocTemplate(
        str(output_path), pagesize=letter,
        rightMargin=inch, leftMargin=inch,
        topMargin=0.85 * inch, bottomMargin=0.85 * inch,
    )

    name_style = ParagraphStyle(
        "CLName", fontName="Helvetica-Bold", fontSize=13, textColor=BLUE, spaceAfter=2
    )
    contact_style = ParagraphStyle(
        "CLContact", fontName="Helvetica", fontSize=10, textColor=GRAY, spaceAfter=18
    )
    body_style = ParagraphStyle(
        "CLBody", fontName="Helvetica", fontSize=11, leading=17, spaceAfter=12
    )

    story: list = []
    story.append(Paragraph(profile.get("full_name", ""), name_style))
    story.append(Paragraph(
        f"{profile.get('email', '')}  |  {profile.get('program', '')}  |  Year {profile.get('year', '')}",
        contact_style,
    ))

    for para in text.split("\n\n"):
        para = para.strip()
        if para:
            story.append(Paragraph(para.replace("\n", "<br/>"), body_style))

    doc.build(story)


def build_resume_pdf(sections: dict, profile: dict, output_path: Path) -> None:
    """
    sections keys: summary, skills (comma-sep string), experience (multi-line)
    """
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.lib.colors import HexColor
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable

    BLUE = HexColor("#003366")
    GRAY = HexColor("#666666")

    doc = SimpleDocTemplate(
        str(output_path), pagesize=letter,
        rightMargin=0.75 * inch, leftMargin=0.75 * inch,
        topMargin=0.75 * inch, bottomMargin=0.75 * inch,
    )

    name_style = ParagraphStyle(
        "RName", fontName="Helvetica-Bold", fontSize=20, textColor=BLUE, spaceAfter=3
    )
    contact_style = ParagraphStyle(
        "RContact", fontName="Helvetica", fontSize=10, textColor=GRAY, spaceAfter=8
    )
    section_style = ParagraphStyle(
        "RSection", fontName="Helvetica-Bold", fontSize=10.5,
        textColor=BLUE, spaceBefore=14, spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "RBody", fontName="Helvetica", fontSize=10, leading=14, spaceAfter=4
    )
    bullet_style = ParagraphStyle(
        "RBullet", fontName="Helvetica", fontSize=10, leading=14,
        leftIndent=14, firstLineIndent=0, spaceAfter=2,
    )
    entry_title_style = ParagraphStyle(
        "REntryTitle", fontName="Helvetica-Bold", fontSize=10, leading=14, spaceAfter=2
    )

    def hr() -> HRFlowable:
        return HRFlowable(width="100%", thickness=0.5, color=GRAY, spaceAfter=6)

    story: list = []

    # ── Header ────────────────────────────────────────────────────────────────
    story.append(Paragraph(profile.get("full_name", ""), name_style))
    contact_parts = [x for x in [
        profile.get("email", ""),
        profile.get("program", ""),
        f"Year {profile.get('year', '')}" if profile.get("year") else "",
    ] if x]
    story.append(Paragraph("  •  ".join(contact_parts), contact_style))
    story.append(HRFlowable(width="100%", thickness=2, color=BLUE, spaceAfter=8))

    # ── Summary ───────────────────────────────────────────────────────────────
    summary = sections.get("summary", "").strip()
    if summary:
        story.append(Paragraph("PROFESSIONAL SUMMARY", section_style))
        story.append(hr())
        story.append(Paragraph(summary, body_style))

    # ── Skills ────────────────────────────────────────────────────────────────
    skills_raw = sections.get("skills", "").strip().strip("[]")
    skills = [s.strip().strip("'\"") for s in skills_raw.split(",") if s.strip().strip("'\"")]
    if skills:
        story.append(Paragraph("TECHNICAL SKILLS", section_style))
        story.append(hr())
        story.append(Paragraph("  •  ".join(skills), body_style))

    # ── Education ─────────────────────────────────────────────────────────────
    story.append(Paragraph("EDUCATION", section_style))
    story.append(hr())
    story.append(Paragraph("<b>University of Victoria</b>  —  Victoria, BC", body_style))

    try:
        year_num = int(profile.get("year", "2"))
    except ValueError:
        year_num = 2
    grad_year = datetime.now().year + max(1, 4 - year_num)
    story.append(Paragraph(
        f"Bachelor of Science, {profile.get('program', 'Computer Science')}  |  Expected {grad_year}",
        body_style,
    ))

    # ── Experience & Projects ─────────────────────────────────────────────────
    experience = sections.get("experience", "").strip()
    if experience:
        story.append(Paragraph("EXPERIENCE & PROJECTS", section_style))
        story.append(hr())

        for line in experience.split("\n"):
            stripped = line.strip()
            if not stripped:
                story.append(Spacer(1, 6))
            elif stripped.startswith("•") or stripped.startswith("-"):
                story.append(Paragraph(f"• {stripped.lstrip('•- ')}", bullet_style))
            else:
                story.append(Paragraph(stripped, entry_title_style))

    doc.build(story)
