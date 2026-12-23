import email
import imaplib
import re
from email.header import decode_header

from src.config import GMAIL_USER, GMAIL_APP_PASSWORD, GMAIL_ALERT_LABEL
from src.db import init_db, is_active, is_email_processed, mark_email_processed
from src.llm_client import generate_json
from src.telegram_bot import notify_job

MAX_EMAILS_PER_RUN = 5

NOISE_SUBJECT_HINTS = (
    "quiz", "impressions", "posts got", "apprentice posted", "training",
    "certification", "bootcamp", "masterclass", "webinar", "course",
    "free english test", "ielts", "toefl", "unsubscribed", "weekly performance",
    "how ai is reshaping", "surprise worth opening", "check out jobs applied",
    "1 new update", "your network", "restart your streak", "titan",
)

JOB_HINTS = (
    "intern", "internship", "hiring", "opening", "opportunity", "vacancy",
    "job alert", "apply", "recruitment",
)


def _decode(val):
    if not val:
        return ""
    out = []
    for chunk, charset in decode_header(val):
        if isinstance(chunk, bytes):
            out.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            out.append(str(chunk))
    return "".join(out)


def _body(msg) -> str:
    if msg.is_multipart():
        for p in msg.walk():
            if p.get_content_type() in ("text/plain", "text/html"):
                try:
                    b = p.get_payload(decode=True)
                    if b:
                        t = b.decode(p.get_content_charset() or "utf-8", errors="replace")
                        return re.sub(r"<[^>]+>", " ", t)[:4000]
                except Exception:
                    continue
        return ""
    try:
        b = msg.get_payload(decode=True)
        if b:
            return b.decode(msg.get_content_charset() or "utf-8", errors="replace")[:4000]
    except Exception:
        pass
    return ""


def parse_alert_with_llm(from_addr, subject, body):
    prompt = f"""
Extract internship/job alert from this email for JobPilot AI.
From: {from_addr}
Subject: {subject}
Body:
{body[:2200]}

Return STRICT JSON:
{{
  "is_job_alert": true/false,
  "company": "...",
  "role": "...",
  "stipend_inr": number_or_null,
  "work_mode": "remote|hybrid|onsite|unknown",
  "location": "...",
  "apply_email": "email or null",
  "apply_link": "url or null",
  "raw_summary": "short"
}}
"""
    try:
        return generate_json(prompt)
    except Exception as e:
        print(f"[gmail] LLM parse error: {e}", flush=True)
        return None


def _looks_like_noise(subject: str, body: str) -> bool:
    low_sub = subject.lower()
    if any(k in low_sub for k in NOISE_SUBJECT_HINTS):
        return True
    low_body = body[:600].lower()
    if "internshala trainings" in low_body or "earn dual certifications" in low_body:
        return True
    return False


def check_alerts_once():
    init_db()
    if not is_active():
        return
    if not GMAIL_USER or not GMAIL_APP_PASSWORD or GMAIL_APP_PASSWORD.startswith("your"):
        return

    imap = None
    try:
        imap = imaplib.IMAP4_SSL("imap.gmail.com")
        imap.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        imap.select("INBOX")

        status, data = imap.search(
            None,
            "X-GM-RAW",
            f'"label:{GMAIL_ALERT_LABEL} is:unread"',
        )
        ids = data[0].split() if status == "OK" and data and data[0] else []
        print(f"[gmail] {len(ids)} unread under '{GMAIL_ALERT_LABEL}'", flush=True)
        if not ids:
            return

        processed_llm = 0
        skipped_noise = 0

        for num in reversed(ids):
            if processed_llm >= MAX_EMAILS_PER_RUN:
                break

            status, msg_data = imap.fetch(num, "(RFC822)")
            if status != "OK" or not msg_data or not msg_data[0]:
                continue

            # Mark fetched email as read so backlog shrinks and won't refetch
            try:
                imap.store(num, "+FLAGS", "\\Seen")
            except Exception:
                pass

            msg = email.message_from_bytes(msg_data[0][1])
            msg_id = msg.get("Message-ID") or f"uid:{num.decode()}"
            if is_email_processed(msg_id):
                continue

            from_addr = _decode(msg.get("From", ""))
            subject = _decode(msg.get("Subject", ""))
            body = _body(msg)

            if _looks_like_noise(subject, body):
                mark_email_processed(msg_id, "noise")
                skipped_noise += 1
                continue

            low = (from_addr + " " + subject + " " + body[:800]).lower()
            if not any(h in low for h in JOB_HINTS):
                mark_email_processed(msg_id, "nonjob")
                skipped_noise += 1
                continue

            print(f"[gmail] Checking: {subject[:80]}", flush=True)
            parsed = parse_alert_with_llm(from_addr, subject, body)
            processed_llm += 1

            if not parsed or not parsed.get("is_job_alert"):
                mark_email_processed(msg_id, "ignored_alert")
                continue

            apply_link = parsed.get("apply_link")
            if not apply_link:
                m = re.search(r"https?://\S+", body)
                if m:
                    apply_link = m.group(0).strip(").,;\"'")

            apply_email = parsed.get("apply_email")
            if not apply_email:
                m = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", body)
                if m:
                    apply_email = m.group(0)

            job = {
                "company": parsed.get("company") or "Unknown",
                "role": parsed.get("role") or subject,
                "stipend_inr": parsed.get("stipend_inr"),
                "work_mode": parsed.get("work_mode") or "unknown",
                "location": parsed.get("location") or "India",
                "link": apply_link or f"email:{msg_id}",
                "apply_email": apply_email,
                "apply_link": apply_link,
                "source": "gmail_alert",
                "raw_text": body,
            }
            print(f"[gmail] Real alert: {job['company']} | {job['role']}", flush=True)
            notify_job(job)
            mark_email_processed(msg_id, "job_alert")

        print(
            f"[gmail] done: LLM checked={processed_llm}, noise skipped={skipped_noise}",
            flush=True,
        )
    except Exception as e:
        print("[gmail] error:", repr(e), flush=True)
    finally:
        if imap:
            try:
                imap.logout()
            except Exception:
                pass


if __name__ == "__main__":
    check_alerts_once()