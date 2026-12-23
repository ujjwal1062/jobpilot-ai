import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from dateutil import parser as dtparser

from src.config import DATA_DIR
from src.db import get_conn

IST = ZoneInfo("Asia/Kolkata")
ICS_DIR = DATA_DIR / "interviews_ics"
ICS_DIR.mkdir(parents=True, exist_ok=True)


def _availability():
    p = DATA_DIR / "availability.json"
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def parse_dt(s: str):
    if not s:
        return None
    try:
        dt = dtparser.parse(str(s))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=IST)
        return dt.astimezone(IST)
    except Exception:
        return None


def _windows_for_day(dt: datetime):
    avail = _availability()
    day = dt.strftime("%a")
    out = []
    for w in avail.get("available_windows", []):
        if day in (w.get("days") or []):
            try:
                sh, sm = map(int, w["start"].split(":"))
                eh, em = map(int, w["end"].split(":"))
                start = dt.replace(hour=sh, minute=sm, second=0, microsecond=0)
                end = dt.replace(hour=eh, minute=em, second=0, microsecond=0)
                out.append((start, end))
            except Exception:
                pass
    return out


def is_available(dt: datetime) -> bool:
    if dt is None:
        return False
    dt = dt.astimezone(IST)

    if not any(s <= dt <= e for s, e in _windows_for_day(dt)):
        return False

    conn = get_conn()
    rows = conn.execute(
        "SELECT proposed_time, status FROM interviews "
        "WHERE status IN ('pending','scheduled','confirmed')"
    ).fetchall()
    conn.close()

    for r in rows:
        other = parse_dt(r["proposed_time"])
        if other and abs((dt - other).total_seconds()) < 45 * 60:
            return False
    return True


def choose_slot(slots):
    for s in slots or []:
        dt = parse_dt(s)
        if dt and is_available(dt):
            return dt.isoformat()
    return None


def suggest_slots(n=3):
    out = []
    base = datetime.now(IST)
    for day_offset in range(0, 8):
        day = base + timedelta(days=day_offset)
        for start, end in _windows_for_day(day):
            cur = start + timedelta(minutes=30)
            while cur + timedelta(minutes=45) <= end:
                if is_available(cur):
                    out.append(cur.isoformat())
                    if len(out) >= n:
                        return out
                cur += timedelta(minutes=60)
    return out


def _ics_escape(s: str) -> str:
    return (s or "").replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", " ")


def create_ics(company: str, role: str, slot_iso: str, link: str = "") -> str:
    dt = parse_dt(slot_iso)
    if not dt:
        return ""
    end = dt + timedelta(minutes=45)
    uid = f"jobpilot-{int(dt.timestamp())}@local"
    start_u = dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    end_u = end.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    ics = f"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//JobPilotAI//EN
BEGIN:VEVENT
UID:{uid}
DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}
DTSTART:{start_u}
DTEND:{end_u}
SUMMARY:{_ics_escape(company)} - {_ics_escape(role)} Interview
DESCRIPTION:{_ics_escape(link)}
END:VEVENT
END:VCALENDAR
"""
    safe = "".join(c if c.isalnum() else "_" for c in f"{company}_{role}")[:40]
    path = ICS_DIR / f"interview_{safe}_{int(dt.timestamp())}.ics"
    path.write_text(ics, encoding="utf-8")
    return str(path)


def create_pending_interview(company: str, role: str, slot_iso: str, link: str = "", notes: str = ""):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO interviews(company, role, proposed_time, link, notes, status, created_at) "
        "VALUES(?, ?, ?, ?, ?, 'pending', ?)",
        (company, role, slot_iso, link, notes, datetime.utcnow().isoformat()),
    )
    iid = cur.lastrowid
    conn.commit()
    conn.close()
    ics_path = create_ics(company, role, slot_iso, link)
    return iid, ics_path


def mark_interview_scheduled(interview_id: int):
    if not interview_id:
        return
    conn = get_conn()
    conn.execute("UPDATE interviews SET status='scheduled' WHERE id=?", (interview_id,))
    conn.commit()
    conn.close()


def cancel_interview(interview_id: int):
    if not interview_id:
        return
    conn = get_conn()
    conn.execute("UPDATE interviews SET status='cancelled' WHERE id=?", (interview_id,))
    conn.commit()
    conn.close()


def list_interviews():
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM interviews WHERE status IN ('pending','scheduled','confirmed') ORDER BY proposed_time"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]