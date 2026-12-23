import time
import smtplib
from email.message import EmailMessage
from pathlib import Path
from datetime import datetime

import requests

from src.config import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    GMAIL_USER,
    GMAIL_APP_PASSWORD,
    DATA_DIR,
    DAILY_APPLY_LIMIT,
)
from src.db import (
    get_conn, init_db, is_active, set_active,
    is_autopilot, set_autopilot, is_pause_on_interview,
)
from src.priority_engine import score_job
from src.draft_engine import build_draft, build_reply_draft
from src.interview_notes import make_interview_note
from src.company_research import research_company
from src.interview_manager import (
    choose_slot, suggest_slots, create_pending_interview,
    mark_interview_scheduled, cancel_interview, list_interviews,
)

API = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"


def _find_cv_path():
    for p in [
        DATA_DIR / "cv_final.pdf",
        DATA_DIR / "Ujjwal_Bisht_Internship_CV.pdf",
        Path("D:/dont delete ujjwal/JOB_PILOT_AI/data/cv_final.pdf"),
    ]:
        if p.exists():
            return p
    return None


def send_telegram(text: str, buttons=None, chat_id=None):
    target = chat_id or TELEGRAM_CHAT_ID
    payload = {
        "chat_id": target,
        "text": text[:3900],
        "disable_notification": False,
    }
    if buttons:
        payload["reply_markup"] = {"inline_keyboard": buttons}
    try:
        r = requests.post(f"{API}/sendMessage", json=payload, timeout=20)
        data = r.json()
        if not data.get("ok"):
            print("Telegram send error:", data, flush=True)
        return data
    except Exception as e:
        print("Telegram error:", repr(e), flush=True)
        return {"ok": False, "error": str(e)}


def answer_callback(cb_id: str):
    try:
        requests.post(
            f"{API}/answerCallbackQuery",
            json={"callback_query_id": cb_id},
            timeout=10,
        )
    except Exception:
        pass


def get_draft(draft_id: int):
    conn = get_conn()
    row = conn.execute("SELECT * FROM drafts WHERE id=?", (draft_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_draft_status(draft_id: int, status: str):
    conn = get_conn()
    conn.execute("UPDATE drafts SET status=? WHERE id=?", (status, draft_id))
    conn.commit()
    conn.close()


def today_sent_count() -> int:
    conn = get_conn()
    row = conn.execute(
        "SELECT COUNT(*) AS c FROM drafts WHERE status='sent' AND substr(created_at,1,10)=date('now')"
    ).fetchone()
    conn.close()
    return row["c"] if row else 0


def send_email_with_cv(to_email: str, subject: str, body: str) -> str:
    if not GMAIL_USER or not GMAIL_APP_PASSWORD or GMAIL_APP_PASSWORD.startswith("your"):
        raise RuntimeError("Gmail App Password missing in secrets.enc")
    msg = EmailMessage()
    msg["From"] = f"Ujjwal Bisht <{GMAIL_USER}>"
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(
        body
        + "\n\n--\nUjjwal Bisht\nDelhi, India | +91 YOUR_PHONE\nhttps://github.com/ujjwal1062"
    )
    cv_path = _find_cv_path()
    if cv_path and cv_path.exists():
        msg.add_attachment(
            cv_path.read_bytes(),
            maintype="application",
            subtype="pdf",
            filename="Ujjwal_Bisht_Internship_CV.pdf",
        )
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.send_message(msg)
    return f"Sent application with CV to {to_email}"


def send_plain_email(to_email: str, subject: str, body: str) -> str:
    if not GMAIL_USER or not GMAIL_APP_PASSWORD or GMAIL_APP_PASSWORD.startswith("your"):
        raise RuntimeError("Gmail App Password missing in secrets.enc")
    msg = EmailMessage()
    msg["From"] = f"Ujjwal Bisht <{GMAIL_USER}>"
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(
        body
        + "\n\n--\nUjjwal Bisht\nDelhi, India | +91 YOUR_PHONE\nhttps://github.com/ujjwal1062"
    )
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        server.send_message(msg)
    return f"Sent reply to {to_email}"


def notify_job(job: dict, chat_id=None):
    init_db()
    if not is_active():
        return

    scored = score_job(
        role=job.get("role", ""),
        stipend_inr=job.get("stipend_inr"),
        work_mode=job.get("work_mode", ""),
        text=job.get("raw_text", ""),
    )
    print("Scored job:", scored, flush=True)
    if scored.get("reject"):
        return

    company = job.get("company") or "Unknown"
    research = research_company(company, job.get("role", ""), job.get("raw_text", ""))
    print("Company research:", research.get("summary"), flush=True)

    job["stipend_inr"] = scored["audit"]["stipend_inr"]
    job["total_score"] = scored["total_score"]
    job["scam_risk"] = scored["audit"]["scam_risk"]

    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT OR IGNORE INTO jobs(
            company, role, stipend_inr, work_mode, location, link,
            total_score, scam_risk, status, created_at,
            apply_email, apply_link, source, raw_text
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'new', datetime('now'), ?, ?, ?, ?)
        """,
        (
            job.get("company"),
            job.get("role"),
            job.get("stipend_inr"),
            job.get("work_mode"),
            job.get("location"),
            job.get("link"),
            job.get("total_score"),
            job.get("scam_risk"),
            job.get("apply_email"),
            job.get("apply_link") or job.get("link"),
            job.get("source"),
            (job.get("raw_text") or "")[:6000],
        ),
    )
    conn.commit()
    row = conn.execute("SELECT id, status FROM jobs WHERE link=?", (job.get("link"),)).fetchone()
    conn.close()
    if row:
        job["id"] = row["id"]
        if row["status"] in ("applied", "sent"):
            print("Already applied; skipping duplicate.", flush=True)
            return

    draft = build_draft(job)
    did = draft["draft_id"]
    apply_email = draft.get("apply_email") or job.get("apply_email")

    base_text = (
        f"ðŸš¨ JobPilot Match {job['total_score']}/100\n"
        f"{company} â€” {job.get('role','')}\n"
        f"Pay: â‚¹{job.get('stipend_inr','?')}/mo | Mode: {job.get('work_mode','?')} | {job.get('location','')}\n"
        f"Scam risk: {job.get('scam_risk',0)}/100\n"
        f"Company: {research.get('summary','')[:300]}\n"
        f"Why: {scored.get('tradeoff_note','')}\n\n"
        f"Auto-draft ({draft.get('best_project')}):\n{draft.get('body','')[:260]}...\n\n"
        f"Explain: {draft.get('explanation','')}\n\n"
        f"Apply email: {apply_email or 'not found (use link)'}\n"
        f"Link: {draft.get('apply_link') or job.get('link') or ''}"
    )

    if is_autopilot() and apply_email and "@" in apply_email:
        try:
            res = send_email_with_cv(apply_email, draft["subject"], draft["body"])
            update_draft_status(did, "sent")
            conn = get_conn()
            conn.execute("UPDATE jobs SET status='applied' WHERE id=?", (job["id"],))
            conn.commit()
            conn.close()
            send_telegram(f"ðŸ¤– Autopilot applied:\n{company} â€” {job.get('role','')}\n{res}", chat_id=chat_id)
            return
        except Exception as e:
            print("autopilot send error:", repr(e), flush=True)
            send_telegram(f"Autopilot send failed; approval needed:\n{e}", chat_id=chat_id)

    buttons = [
        [{"text": "âœ… Send Now", "callback_data": f"send:{did}"}],
        [{"text": "ðŸ“– Full Draft", "callback_data": f"show:{did}"}],
        [{"text": "â­ Skip", "callback_data": f"skip:{did}"}],
        [{"text": "â¸ Pause Bot", "callback_data": "pause"}],
    ]
    send_telegram(base_text, buttons, chat_id=chat_id)


def notify_recruiter_email(email_info: dict, chat_id=None):
    init_db()
    if not is_active():
        return
    if email_info.get("email_type") == "SPAM" and not email_info.get("reply_needed"):
        return

    slots = email_info.get("proposed_slots") or []
    chosen = choose_slot(slots)
    if chosen:
        email_info["chosen_slot"] = chosen
    else:
        email_info["chosen_slot"] = None
        if slots:
            email_info["suggested_slots"] = suggest_slots(3)
            email_info["conflict_note"] = "Proposed slot(s) conflict with college/other interviews."

    if email_info.get("chosen_slot"):
        iid, ics_path = create_pending_interview(
            email_info.get("company") or "Recruiter",
            email_info.get("role") or "Intern",
            email_info["chosen_slot"],
            "",
            "",
        )
        email_info["interview_id"] = iid
        print("Pending interview created:", iid, email_info["chosen_slot"], flush=True)

    reply = build_reply_draft(email_info)
    did = reply["draft_id"]

    slots_text = ", ".join(email_info.get("proposed_slots") or []) or "See email"
    chosen_text = email_info.get("chosen_slot") or "CONFLICT / none"
    notes = "\n".join(f"- {n}" for n in (reply.get("notes") or []))

    text = (
        f"ðŸ“… Recruiter {reply.get('email_type')}: {reply.get('company','')} â€” {reply.get('role','')}\n"
        f"Proposed slots: {slots_text}\n"
        f"Chosen conflict-free slot: {chosen_text}\n\n"
        f"Auto-reply draft:\n{reply.get('reply_body','')[:300]}...\n\n"
        f"Explain: {reply.get('explanation','')}\n\n"
        f"Prep notes:\n{notes}"
    )
    buttons = [
        [{"text": "âœ… Send Reply", "callback_data": f"send:{did}"}],
        [{"text": "ðŸ“– Full Draft", "callback_data": f"show:{did}"}],
        [{"text": "â­ Skip", "callback_data": f"skip:{did}"}],
        [{"text": "â¸ Pause Bot", "callback_data": "pause"}],
    ]
    send_telegram(text, buttons, chat_id=chat_id)


def handle_update(update: dict):
    print("Incoming update:", update, flush=True)

    if "message" in update and "text" in update["message"]:
        msg = update["message"]
        txt = msg["text"].strip()
        low = txt.lower()
        incoming_chat_id = msg.get("chat", {}).get("id")

        if low.startswith("/start") or low.startswith("/resume"):
            set_active(True)
            send_telegram("â–¶ï¸ JobPilot active.", chat_id=incoming_chat_id)
        elif low.startswith("/pause"):
            set_active(False)
            send_telegram("â¸ JobPilot paused.", chat_id=incoming_chat_id)
        elif low.startswith("/autopilot on"):
            set_autopilot(True)
            send_telegram("ðŸ¤– Autopilot ON: verified email jobs will be sent automatically.", chat_id=incoming_chat_id)
        elif low.startswith("/autopilot off"):
            set_autopilot(False)
            send_telegram("ðŸ›‘ Autopilot OFF: approval required again.", chat_id=incoming_chat_id)
        elif low.startswith("/status"):
            send_telegram(
                f"JobPilot: {'ACTIVE â–¶ï¸' if is_active() else 'PAUSED â¸'}\n"
                f"Autopilot: {'ON ðŸ¤–' if is_autopilot() else 'OFF ðŸ›‘'}\n"
                f"Today sent: {today_sent_count()}/{DAILY_APPLY_LIMIT}\n"
                f"Chat ID: {incoming_chat_id}",
                chat_id=incoming_chat_id,
            )
        elif low.startswith("/interviews"):
            rows = list_interviews()
            if not rows:
                send_telegram("No pending/scheduled interviews.", chat_id=incoming_chat_id)
            else:
                lines = [
                    f"#{r['id']} {r['company']} â€” {r['role']} | {r['proposed_time']} | {r['status']}"
                    for r in rows
                ]
                send_telegram("\n".join(lines), chat_id=incoming_chat_id)
        elif low.startswith("/test_draft"):
            try:
                sample = {
                    "company": "Demo AI Labs",
                    "role": "AI/ML Intern",
                    "stipend_inr": 20000,
                    "work_mode": "Remote",
                    "location": "Remote / India",
                    "link": "https://example.com/demo-job",
                    "apply_email": "demo@example.com",
                    "apply_link": "https://example.com/demo-job",
                    "source": "test",
                    "raw_text": "Paid AI/ML internship stipend â‚¹20,000/month remote. Requires Python, PyTorch, XGBoost, LLM/RAG experience.",
                }
                notify_job(sample, chat_id=incoming_chat_id)
            except Exception as e:
                print("test_draft error:", repr(e), flush=True)
                send_telegram(f"test_draft failed:\n{repr(e)}", chat_id=incoming_chat_id)
        else:
            send_telegram(
                "Commands: /status, /test_draft, /pause, /resume, /autopilot on, /autopilot off, /interviews",
                chat_id=incoming_chat_id,
            )
        return

    if "callback_query" not in update:
        return

    cq = update["callback_query"]
    data = cq.get("data", "")
    incoming_chat_id = cq.get("message", {}).get("chat", {}).get("id")
    answer_callback(cq["id"])

    if data == "pause":
        set_active(False)
        send_telegram("â¸ JobPilot paused.", chat_id=incoming_chat_id)
        return
    if data == "resume":
        set_active(True)
        send_telegram("â–¶ï¸ JobPilot resumed.", chat_id=incoming_chat_id)
        return

    action, _, did_str = data.partition(":")
    if not did_str.isdigit():
        return
    did = int(did_str)
    draft = get_draft(did)
    if not draft:
        send_telegram("Draft not found.", chat_id=incoming_chat_id)
        return

    if action == "skip":
        if draft.get("interview_id"):
            cancel_interview(draft["interview_id"])
        update_draft_status(did, "skipped")
        send_telegram("â­ Skipped draft.", chat_id=incoming_chat_id)
    elif action == "show":
        text = (
            f"ðŸ“– Full Draft #{did} ({draft.get('draft_type')} / {draft.get('project_used')})\n"
            f"To: {draft.get('apply_email') or draft.get('reply_to') or '(portal link)'}\n"
            f"Subject: {draft.get('subject')}\n\n"
            f"{draft.get('body')}\n\n"
            f"Explanation: {draft.get('explanation')}"
        )
        send_telegram(text, chat_id=incoming_chat_id)
    elif action == "send":
        if not is_active():
            send_telegram("Bot is paused. Send /resume first.", chat_id=incoming_chat_id)
            return
        if today_sent_count() >= DAILY_APPLY_LIMIT:
            send_telegram(f"Daily limit reached ({DAILY_APPLY_LIMIT}).", chat_id=incoming_chat_id)
            return
        dtype = draft.get("draft_type") or "apply"
        try:
            if dtype == "reply":
                to_addr = draft.get("reply_to")
                if not to_addr:
                    send_telegram("No recruiter address.", chat_id=incoming_chat_id)
                    return
                res = send_plain_email(to_addr, draft["subject"], draft["body"])
                update_draft_status(did, "sent")
                if draft.get("interview_id"):
                    mark_interview_scheduled(draft["interview_id"])
                    if is_pause_on_interview():
                        set_autopilot(False)
                        send_telegram(
                            "ðŸ“… Interview scheduled. Autopilot paused to avoid conflicts. Send /autopilot on to resume.",
                            chat_id=incoming_chat_id,
                        )
                send_telegram(f"âœ… {res}", chat_id=incoming_chat_id)
            else:
                to_addr = draft.get("apply_email")
                if to_addr and "@" in to_addr:
                    res = send_email_with_cv(to_addr, draft["subject"], draft["body"])
                    update_draft_status(did, "sent")
                    conn = get_conn()
                    if draft.get("job_id"):
                        conn.execute("UPDATE jobs SET status='applied' WHERE id=?", (draft["job_id"],))
                        conn.commit()
                    conn.close()
                    send_telegram(f"âœ… {res}", chat_id=incoming_chat_id)
                else:
                    link = draft.get("apply_link") or ""
                    update_draft_status(did, "approved")
                    send_telegram(
                        f"âœ… Marked approved. No direct email; apply via portal:\n{link}",
                        chat_id=incoming_chat_id,
                    )
        except Exception as e:
            print("send error:", repr(e), flush=True)
            send_telegram(f"Send failed:\n{repr(e)}", chat_id=incoming_chat_id)


def poll_forever():
    init_db()
    offset = 0
    print("Telegram bot polling started...", flush=True)
    while True:
        try:
            url = f"{API}/getUpdates?offset={offset+1}&timeout=10"
            r = requests.get(url, timeout=20).json()
            if r.get("ok"):
                for upd in r.get("result", []):
                    offset = max(offset, upd["update_id"])
                    handle_update(upd)
        except Exception as e:
            print("Poll error:", repr(e), flush=True)
        time.sleep(1)


if __name__ == "__main__":
    poll_forever()