import re
from pathlib import Path
from datetime import datetime
from src.llm_client import generate_json
from src.config import DATA_DIR

NOTES_DIR = DATA_DIR / "knowledge_base" / "interview_notes"
NOTES_DIR.mkdir(parents=True, exist_ok=True)

def make_interview_note(company: str, role: str, context: str = "") -> dict:
    prompt = f"""
Create concise interview preparation notes for Ujjwal Bisht (BCA student, CGPA 8.0/10, two Zenodo preprints, ML + RAG projects) interviewing for:
Company: {company}
Role: {role}
Context / recruiter email / JD:
{(context or "")[:3000]}

Return STRICT JSON:
{{
  "title": "{company} — {role} Interview Prep",
  "company_summary": "1-2 lines about company/role",
  "fit_points": ["bullet with SmartRent/Kompass/Grokking metric", "..."],
  "likely_questions": ["5 likely technical/HR questions"],
  "star_stories": ["3 short STAR stories using SmartRent, Kompass, Grokking"],
  "questions_to_ask": ["3 smart questions to recruiter"],
  "logistics": "WFH/hybrid/Delhi college class caution and interview slot advice"
}}
"""
    data = generate_json(prompt)

    slug = re.sub(r"[^a-zA-Z0-9]+", "_", f"{company}_{role}").strip("_").lower()[:60]
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    path = NOTES_DIR / f"interview_{slug}_{ts}.md"

    md = f"# {data.get('title', company + ' - ' + role)}\n\n"
    md += f"**Company/Role:** {data.get('company_summary', '')}\n\n"
    md += "## Why I Fit\n"
    for x in data.get("fit_points", []):
        md += f"- {x}\n"
    md += "\n## Likely Questions\n"
    for x in data.get("likely_questions", []):
        md += f"- {x}\n"
    md += "\n## STAR Stories (Projects)\n"
    for x in data.get("star_stories", []):
        md += f"- {x}\n"
    md += "\n## Questions to Ask Recruiter\n"
    for x in data.get("questions_to_ask", []):
        md += f"- {x}\n"
    md += f"\n## Logistics & College/WFH Note\n{data.get('logistics', '')}\n"

    path.write_text(md, encoding="utf-8")
    data["path"] = str(path)
    data["markdown"] = md
    return data