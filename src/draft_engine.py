import json
from datetime import datetime
from src.config import DATA_DIR
from src.llm_client import generate_json
from src.db import get_conn

PROFILE_PATH = DATA_DIR / "profile.json"
AVAIL_PATH = DATA_DIR / "availability.json"


def _load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def build_draft(job: dict) -> dict:
    profile = _load_json(PROFILE_PATH)

    prompt = f"""
You are JobPilot AI drafting a tailored internship application for Ujjwal Bisht.
Goal: get paid internship fast (AI/ML, Applied AI, Data Science, Python ML), prefer Remote/WFH or Hybrid Delhi NCR due to BCA college classes.

Candidate profile JSON:
{json.dumps(profile, ensure_ascii=False)}

Job details:
Company: {job.get('company', '')}
Role: {job.get('role', '')}
Stipend: {job.get('stipend_inr', '')} INR/month
Work mode: {job.get('work_mode', '')}
Location: {job.get('location', '')}
Link: {job.get('link', '')}
Job text:
{(job.get('raw_text') or '')[:3500]}

Rules:
1. Choose exactly one best project to highlight: "smartrent", "kompass", or "grokking".
   - ML / XGBoost / regression / quantile / tabular -> smartrent
   - RAG / LLM / agent / vector db -> kompass
   - PyTorch / transformer / deep learning research -> grokking
2. Write a 110-150 word professional application email body (no fake claims, use only verified metrics from profile).
3. Mention remote/hybrid availability naturally if relevant, and willingness to interview quickly.
4. Explain in plain English (3-4 sentences) why this project/angle was chosen, what concrete metrics were used, and any caution.
5. Subject must be concise and specific.

Return STRICT JSON:
{{
  "best_project": "smartrent|kompass|grokking",
  "subject": "...",
  "body": "...",
  "explanation": "..."
}}
"""
    result = generate_json(prompt)

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO drafts(
            job_id, project_used, subject, body, explanation, status,
            created_at, draft_type, apply_email, apply_link, reply_to
        )
        VALUES (?, ?, ?, ?, ?, 'pending', ?, 'apply', ?, ?, NULL)
        """,
        (
            job.get("id"),
            result.get("best_project"),
            result.get("subject"),
            result.get("body"),
            result.get("explanation"),
            datetime.utcnow().isoformat(),
            job.get("apply_email"),
            job.get("apply_link") or job.get("link"),
        ),
    )
    draft_id = cur.lastrowid
    conn.commit()
    conn.close()

    result["draft_id"] = draft_id
    result["draft_type"] = "apply"
    return result


def build_reply_draft(email_info: dict) -> dict:
    avail = _load_json(AVAIL_PATH)
    chosen_slot = email_info.get("chosen_slot")
    suggested_slots = email_info.get("suggested_slots") or []
    conflict_note = email_info.get("conflict_note") or ""

    prompt = f"""
You are JobPilot AI drafting a concise professional reply to a recruiter email for Ujjwal Bisht (BCA student, CGPA 8.0/10, AI/ML + RAG projects).
Candidate availability JSON:
{json.dumps(avail, ensure_ascii=False)}

Recruiter email:
From: {email_info.get('from', '')}
Subject: {email_info.get('subject', '')}
Body:
{(email_info.get('body') or '')[:3000]}

Interview scheduling context:
Chosen free slot (Asia/Kolkata): {chosen_slot}
Suggested alternative slots if conflict: {suggested_slots}
Conflict note: {conflict_note}

Task:
- Classify email type: INTERVIEW_REQUEST, ASSESSMENT, QUESTION, OFFER, REJECTION, SPAM.
- If reply needed:
  - If chosen_slot exists, confirm that exact slot politely and ask for meeting link/platform.
  - If chosen_slot is null and suggested_slots exist, say you cannot make the proposed slot and offer suggested alternatives.
  - If no slots, say you are available and ask for options; mention remote/hybrid/delhi ncr, college classes ongoing.
- Provide 3-4 interview prep notes bullets for Ujjwal.

Return STRICT JSON:
{{
  "email_type": "INTERVIEW_REQUEST|ASSESSMENT|QUESTION|OFFER|REJECTION|SPAM",
  "reply_needed": true/false,
  "company": "...",
  "role": "...",
  "proposed_slots": ["..."],
  "reply_subject": "...",
  "reply_body": "...",
  "explanation": "...",
  "notes": ["..."]
}}
"""
    result = generate_json(prompt)

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO drafts(
            job_id, project_used, subject, body, explanation, status,
            created_at, draft_type, apply_email, apply_link, reply_to,
            chosen_slot, interview_id
        )
        VALUES (NULL, ?, ?, ?, ?, 'pending', ?, 'reply', NULL, ?, ?, ?, ?)
        """,
        (
            result.get("email_type"),
            result.get("reply_subject"),
            result.get("reply_body"),
            result.get("explanation"),
            datetime.utcnow().isoformat(),
            email_info.get("reply_link"),
            email_info.get("from"),
            email_info.get("chosen_slot"),
            email_info.get("interview_id"),
        ),
    )
    draft_id = cur.lastrowid
    conn.commit()
    conn.close()

    result["draft_id"] = draft_id
    result["draft_type"] = "reply"
    return result