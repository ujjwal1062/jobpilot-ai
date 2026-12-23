import email
import imaplib
import re
from datetime import datetime, timedelta
from email.header import decode_header

from src.config import GMAIL_USER, GMAIL_APP_PASSWORD
from src.db import init_db, is_active, is_email_processed, mark_email_processed
from src.llm_client import generate_json
from src.telegram_bot import notify_recruiter_email

MAX_RECRUITER_EMAILS_PER_RUN = 3

IGNORE_SENDERS = (
    "internshala", "unstop", "indeed", "linkedin", "naukri", "wellfound",
    "google", "youtube", "facebook", "twitter", "instagram", "github",
    "openai", "anthropic", "groq", "amazon", "flipkart", "swiggy",
    "zomato", "paytm", "hdfc", "icici", "sbi", "noreply", "no-reply",
    "newsletter", "notifications", "alerts", "digest", "mailer", "promo",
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


def _body(msg):
    if msg.is_multipart():
        for p in msg.walk():
            if p.get_content_type() in ("text/plain", "text/html"):
                try:
                    b = p.get_payload(decode=True)
                    if b:
                        t = b.decode(p.get_content_charset() or "utf-8", errors="replace")
                        return re.sub(r"<[^>]+>", " ", t)[:3500]
                except Exception:
                    continue
        return ""
    try:
        b = msg.get_payload(decode=True)
        if b:
            return b.decode(msg.get_content_charset() or "utf-8", errors="replace")[:3500]
    except Exception:
        pass
    return ""


def classify_email_with_llm(from_addr, subject, body):
    prompt = f"""
Classify this recruiter email for Ujjwal Bisht (BCA student, AI/ML internships).
From: {from_addr}
Subject: {subject}
Body:
{body[:2000]}

Return STRICT JSON:
{{
  "type": "INTERVIEW_REQUEST|ASSESSMENT|QUESTION|OFFER|REJECTION|SPAM",
  "company": "...",
  "role": "...",
  "proposed_slots": ["ISO 8601 with +05:30 if possible, else natural date/time string"],
  "reply_needed": true/false,
  "reply_subject": "...",
  "reply_body": "...",
  "explanation": "...",
  "notes": ["3-4 prep bullets"]
}}
"""
    try:
        return generate_json(prompt)
    except Exception as e:
        print("[inbox] LLM classify error:", repr(e), flush=True)
        return None


def check_inbox_once():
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

        since = (datetime.utcnow() - timedelta(days=1)).strftime("%d-%b-%Y")
        status, data = imap.search(None, "UNSEEN", "SINCE", since)
        ids = data[0].split() if status == "OK" and data and data[0] else []
        print(f"[inbox] {len(ids)} unread since yesterday", flush=True)
        if not ids:
            return

        processed = 0
        for num in reversed(ids):
            if processed >= MAX_RECRUITER_EMAILS_PER_RUN:
                break

            status, msg_data = imap.fetch(num, "(RFC822)")
            if status != "OK" or not msg_data or not msg_data[0]:
                continue
            msg = email.message_from_bytes(msg_data[0][1])
            msg_id = msg.get("Message-ID") or f"uid:{num.decode()}"
            if is_email_processed(msg_id):
                continue

            from_addr = _decode(msg.get("From", ""))
            subject = _decode(msg.get("Subject", ""))
            body = _body(msg)

            low = (from_addr + " " + subject).lower()
            if any(x in low for x in IGNORE_SENDERS):
                mark_email_processed(msg_id, "ignored_sender")
                continue

            print(f"[inbox] Checking: {from_addr} | {subject}", flush=True)
            classified = classify_email_with_llm(from_addr, subject, body)
            processed += 1
            if not classified:
                continue

            etype = (classified.get("type") or "SPAM").upper()
            if etype in ("SPAM", "REJECTION"):
                mark_email_processed(msg_id, f"ignore_{etype}")
                continue
            if not classified.get("reply_needed"):
                mark_email_processed(msg_id, f"no_reply_{etype}")
                continue

            m = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", from_addr)
            reply_to = m.group(0) if m else from_addr

            info = {
                "from": reply_to,
                "subject": subject,
                "body": body,
                "email_type": etype,
                "company": classified.get("company") or "Recruiter",
                "role": classified.get("role") or "Intern",
                "proposed_slots": classified.get("proposed_slots") or [],
                "reply_subject": classified.get("reply_subject") or f"Re: {subject}",
                "reply_body": classified.get("reply_body") or "",
                "explanation": classified.get("explanation") or "",
                "notes": classified.get("notes") or [],
            }
            print(f"[inbox] {etype}: {info['company']} | {info['role']}", flush=True)
            notify_recruiter_email(info)
            mark_email_processed(msg_id, f"recruiter_{etype}")

    except Exception as e:
        print("[inbox] error:", repr(e), flush=True)
    finally:
        if imap:
            try:
                imap.logout()
            except Exception:
                pass


if __name__ == "__main__":
    check_inbox_once()