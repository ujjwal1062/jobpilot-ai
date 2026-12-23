import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "jobpilot.db"


def get_conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_column(conn, table, column, decl):
    cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")


def init_db():
    conn = get_conn()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    );

    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company TEXT,
        role TEXT,
        stipend_inr INTEGER,
        work_mode TEXT,
        location TEXT,
        link TEXT UNIQUE,
        total_score INTEGER,
        scam_risk INTEGER,
        status TEXT DEFAULT 'new',
        created_at TEXT
    );

    CREATE TABLE IF NOT EXISTS drafts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER,
        project_used TEXT,
        subject TEXT,
        body TEXT,
        explanation TEXT,
        status TEXT DEFAULT 'pending',
        created_at TEXT,
        FOREIGN KEY(job_id) REFERENCES jobs(id)
    );

    CREATE TABLE IF NOT EXISTS interviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company TEXT,
        role TEXT,
        proposed_time TEXT,
        link TEXT,
        notes TEXT,
        status TEXT DEFAULT 'pending',
        created_at TEXT
    );

    CREATE TABLE IF NOT EXISTS processed_emails (
        msg_id TEXT PRIMARY KEY,
        kind TEXT,
        created_at TEXT
    );

    CREATE TABLE IF NOT EXISTS company_cache (
        company TEXT PRIMARY KEY,
        data TEXT,
        updated_at TEXT
    );
    """)

    _ensure_column(conn, "jobs", "apply_email", "TEXT")
    _ensure_column(conn, "jobs", "apply_link", "TEXT")
    _ensure_column(conn, "jobs", "source", "TEXT")
    _ensure_column(conn, "jobs", "raw_text", "TEXT")

    _ensure_column(conn, "drafts", "draft_type", "TEXT DEFAULT 'apply'")
    _ensure_column(conn, "drafts", "apply_email", "TEXT")
    _ensure_column(conn, "drafts", "apply_link", "TEXT")
    _ensure_column(conn, "drafts", "reply_to", "TEXT")
    _ensure_column(conn, "drafts", "chosen_slot", "TEXT")
    _ensure_column(conn, "drafts", "interview_id", "INTEGER")

    conn.commit()
    conn.close()


def get_setting(key: str, default=None):
    conn = get_conn()
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else default


def set_setting(key: str, value: str):
    conn = get_conn()
    conn.execute(
        "INSERT INTO settings(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, str(value)),
    )
    conn.commit()
    conn.close()


def is_active() -> bool:
    return get_setting("active", "1") == "1"


def set_active(flag: bool):
    set_setting("active", "1" if flag else "0")


def is_autopilot() -> bool:
    return get_setting("autopilot", "0") == "1"


def set_autopilot(flag: bool):
    set_setting("autopilot", "1" if flag else "0")


def is_pause_on_interview() -> bool:
    return get_setting("pause_on_interview", "1") == "1"


def is_email_processed(msg_id: str) -> bool:
    if not msg_id:
        return False
    conn = get_conn()
    row = conn.execute(
        "SELECT 1 FROM processed_emails WHERE msg_id=?", (msg_id,)
    ).fetchone()
    conn.close()
    return row is not None


def mark_email_processed(msg_id: str, kind: str):
    if not msg_id:
        return
    conn = get_conn()
    conn.execute(
        "INSERT OR IGNORE INTO processed_emails(msg_id, kind, created_at) VALUES(?, ?, ?)",
        (msg_id, kind, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("DB ready:", DB_PATH)