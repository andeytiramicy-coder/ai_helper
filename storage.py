import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent / "data" / "lead_radar.db"


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=DELETE;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT NOT NULL DEFAULT '',
                repo TEXT NOT NULL DEFAULT '',
                topic TEXT NOT NULL DEFAULT '',
                lead_name TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                twitter TEXT NOT NULL DEFAULT '',
                website TEXT NOT NULL DEFAULT '',
                github TEXT NOT NULL DEFAULT '',
                summary TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'NEW',
                pitch_text TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                sent_at TEXT NOT NULL DEFAULT ''
            )
            """
        )
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(leads);").fetchall()}
        if "summary" not in cols:
            conn.execute("ALTER TABLE leads ADD COLUMN summary TEXT NOT NULL DEFAULT '';")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_leads_github ON leads(github);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_leads_email ON leads(email);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status);")


def upsert_lead(data: dict[str, Any]) -> tuple[int, bool]:
    init_db()
    github = (data.get("github") or "").strip()
    email = (data.get("email") or "").strip().lower()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_conn() as conn:
        existing = None
        if github:
            existing = conn.execute("SELECT id FROM leads WHERE github = ?", (github,)).fetchone()
        if not existing and email:
            existing = conn.execute("SELECT id FROM leads WHERE lower(email) = ?", (email,)).fetchone()

        if existing:
            lead_id = int(existing["id"])
            conn.execute(
                """
                UPDATE leads
                SET company = COALESCE(NULLIF(?, ''), company),
                    repo = COALESCE(NULLIF(?, ''), repo),
                    topic = COALESCE(NULLIF(?, ''), topic),
                    lead_name = COALESCE(NULLIF(?, ''), lead_name),
                    email = COALESCE(NULLIF(?, ''), email),
                    twitter = COALESCE(NULLIF(?, ''), twitter),
                    website = COALESCE(NULLIF(?, ''), website),
                    summary = COALESCE(NULLIF(?, ''), summary),
                    pitch_text = COALESCE(NULLIF(?, ''), pitch_text)
                WHERE id = ?
                """,
                (
                    (data.get("company") or "").strip(),
                    (data.get("repo") or "").strip(),
                    (data.get("topic") or "").strip(),
                    (data.get("lead_name") or "").strip(),
                    email,
                    (data.get("twitter") or "").strip(),
                    (data.get("website") or "").strip(),
                    (data.get("summary") or "").strip(),
                    (data.get("pitch_text") or "").strip(),
                    lead_id,
                ),
            )
            return lead_id, False

        cur = conn.execute(
            """
            INSERT INTO leads (
                company, repo, topic, lead_name, email,
                twitter, website, github, summary, status, pitch_text, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                (data.get("company") or "").strip(),
                (data.get("repo") or "").strip(),
                (data.get("topic") or "").strip(),
                (data.get("lead_name") or "").strip(),
                email,
                (data.get("twitter") or "").strip(),
                (data.get("website") or "").strip(),
                github,
                (data.get("summary") or "").strip(),
                (data.get("status") or "NEW").strip(),
                (data.get("pitch_text") or "").strip(),
                now,
            ),
        )
        return int(cur.lastrowid), True


def list_leads(only_with_email: bool = False, status: str = "") -> list[dict[str, Any]]:
    init_db()
    clauses: list[str] = []
    params: list[Any] = []
    if only_with_email:
        clauses.append("email != ''")
    if status and status.upper() != "ALL":
        clauses.append("status = ?")
        params.append(status.upper())

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"SELECT * FROM leads {where} ORDER BY id DESC"
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def update_lead_status(lead_id: int, status: str) -> bool:
    init_db()
    with get_conn() as conn:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if status.strip().upper() == "SENT" else ""
        cur = conn.execute(
            "UPDATE leads SET status = ?, sent_at = CASE WHEN ? != '' THEN ? ELSE sent_at END WHERE id = ?",
            (status.strip().upper(), now, now, lead_id),
        )
        return cur.rowcount > 0


def update_lead_pitch(lead_id: int, pitch_text: str) -> bool:
    init_db()
    with get_conn() as conn:
        cur = conn.execute("UPDATE leads SET pitch_text = ? WHERE id = ?", (pitch_text.strip(), lead_id))
        return cur.rowcount > 0


def get_daily_sent_count() -> int:
    init_db()
    today = datetime.now().strftime("%Y-%m-%d")
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM leads WHERE status = 'SENT' AND sent_at LIKE ?",
            (today + "%",),
        ).fetchone()
    return int(row["cnt"]) if row else 0
