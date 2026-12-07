import json
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

IST = timezone(timedelta(hours=5, minutes=30))

# Stores SQLite database at <project_root>/data/calls.db
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_DB_DIR = _PROJECT_ROOT / "data"
_DB_PATH = _DB_DIR / "calls.db"


def _connect() -> sqlite3.Connection:
    _DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS calls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT UNIQUE,
                call_date TEXT NOT NULL,
                call_time TEXT NOT NULL,
                created_at TEXT NOT NULL,
                name TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                language TEXT DEFAULT '',
                duration TEXT DEFAULT '',
                about TEXT DEFAULT '',
                conclusion TEXT DEFAULT '',
                priority TEXT DEFAULT 'Normal',
                intent TEXT DEFAULT 'General',
                tags TEXT DEFAULT '[]',
                ended_reason TEXT DEFAULT 'completed'
            )
            """
        )
        conn.commit()


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    raw_tags = row["tags"] or "[]"
    try:
        tags = json.loads(raw_tags)
        if not isinstance(tags, list):
            tags = []
    except Exception:
        tags = []

    return {
        "id": row["id"],
        "call_number": row["id"],
        "session_id": row["session_id"] or "",
        "call_date": row["call_date"],
        "call_time": row["call_time"],
        "created_at": row["created_at"],
        "name": row["name"] or "",
        "phone": row["phone"] or "",
        "language": row["language"] or "",
        "duration": row["duration"] or "",
        "about": row["about"] or "",
        "conclusion": row["conclusion"] or "",
        "priority": row["priority"] or "Normal",
        "intent": row["intent"] or "General",
        "tags": tags,
        "ended_reason": row["ended_reason"] or "completed",
    }


def save_call_record(
    session_id: str,
    summary: Dict[str, Any],
    duration: str = "",
    ended_reason: str = "completed",
) -> Dict[str, Any]:
    """Insert or update a call record and return the saved row with call_number, date, and time."""
    init_db()
    now = datetime.now(IST)
    call_date = now.strftime("%d %b %Y")
    call_time = now.strftime("%I:%M %p")
    created_at = now.isoformat(timespec="seconds")

    tags = summary.get("tags") or []
    if not isinstance(tags, list):
        tags = []
    tags_json = json.dumps([str(t) for t in tags[:3]], ensure_ascii=False)

    final_duration = (summary.get("duration") or duration or "").strip()

    with _connect() as conn:
        existing = conn.execute(
            "SELECT id FROM calls WHERE session_id = ?", (session_id,)
        ).fetchone()

        if existing:
            call_id = existing["id"]
            conn.execute(
                """
                UPDATE calls
                SET name = ?, phone = ?, language = ?, duration = ?,
                    about = ?, conclusion = ?, priority = ?, intent = ?,
                    tags = ?, ended_reason = ?
                WHERE id = ?
                """,
                (
                    str(summary.get("name") or "").strip(),
                    str(summary.get("phone") or "").strip(),
                    str(summary.get("language") or "").strip(),
                    final_duration,
                    str(summary.get("about") or "").strip(),
                    str(summary.get("conclusion") or "").strip(),
                    str(summary.get("priority") or "Normal").strip(),
                    str(summary.get("intent") or "General").strip(),
                    tags_json,
                    ended_reason,
                    call_id,
                ),
            )
        else:
            cursor = conn.execute(
                """
                INSERT INTO calls (
                    session_id, call_date, call_time, created_at,
                    name, phone, language, duration,
                    about, conclusion, priority, intent, tags, ended_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    call_date,
                    call_time,
                    created_at,
                    str(summary.get("name") or "").strip(),
                    str(summary.get("phone") or "").strip(),
                    str(summary.get("language") or "").strip(),
                    final_duration,
                    str(summary.get("about") or "").strip(),
                    str(summary.get("conclusion") or "").strip(),
                    str(summary.get("priority") or "Normal").strip(),
                    str(summary.get("intent") or "General").strip(),
                    tags_json,
                    ended_reason,
                ),
            )
            call_id = cursor.lastrowid

        conn.commit()
        row = conn.execute("SELECT * FROM calls WHERE id = ?", (call_id,)).fetchone()
        return _row_to_dict(row)


def list_calls() -> List[Dict[str, Any]]:
    init_db()
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM calls ORDER BY id DESC").fetchall()
        return [_row_to_dict(r) for r in rows]


def delete_call(call_id: int) -> bool:
    init_db()
    with _connect() as conn:
        cur = conn.execute("DELETE FROM calls WHERE id = ?", (call_id,))
        conn.commit()
        return cur.rowcount > 0


_SAMPLE_CALLS = [
    {
        "session_id": "demo-seed-001",
        "call_date": "06 Dec 2026",
        "call_time": "10:15 AM",
        "created_at": "2026-12-06T10:15:00",
        "name": "Rohan Kulkarni",
        "phone": "98450 21478",
        "language": "English",
        "duration": "01:42",
        "about": "Inquired about annual gym membership, student discount, and booked a 1-day free trial session for tomorrow at 7:00 AM.",
        "conclusion": "Hot lead — confirmed 10-digit phone number and scheduled morning trial visit.",
        "priority": "Hot",
        "intent": "Trial Booking",
        "tags": ["Trial", "Annual Plan", "Morning"],
        "ended_reason": "completed",
    },
    {
        "session_id": "demo-seed-002",
        "call_date": "06 Dec 2026",
        "call_time": "02:40 PM",
        "created_at": "2026-12-06T14:40:00",
        "name": "Ananya Sharma",
        "phone": "99001 65320",
        "language": "Hindi",
        "duration": "02:05",
        "about": "Reported lower back pain after a home workout and requested a same-day physiotherapy assessment and insurance confirmation.",
        "conclusion": "Urgent — advised rest and booked a same-day 5:30 PM physiotherapy assessment.",
        "priority": "Urgent",
        "intent": "Physiotherapy",
        "tags": ["Injury", "Same-Day", "Hindi"],
        "ended_reason": "completed",
    },
    {
        "session_id": "demo-seed-003",
        "call_date": "07 Dec 2026",
        "call_time": "09:20 AM",
        "created_at": "2026-12-07T09:20:00",
        "name": "Karthik Reddy",
        "phone": "97412 88904",
        "language": "Telugu",
        "duration": "01:18",
        "about": "Asked about Sunday opening hours, basement parking availability, and Saturday morning Yoga classes for two people.",
        "conclusion": "Shared timings and parking details; requested callback to confirm two Yoga spots.",
        "priority": "Normal",
        "intent": "Class Inquiry",
        "tags": ["Yoga", "Parking", "Telugu"],
        "ended_reason": "completed",
    },
]


def seed_sample_calls_if_empty() -> None:
    """Insert 3 realistic demo capsules only when the database is empty (e.g., fresh deploy)."""
    init_db()
    with _connect() as conn:
        count = conn.execute("SELECT COUNT(*) FROM calls").fetchone()[0]
        if count > 0:
            return
        for item in _SAMPLE_CALLS:
            conn.execute(
                """
                INSERT OR IGNORE INTO calls (
                    session_id, call_date, call_time, created_at,
                    name, phone, language, duration,
                    about, conclusion, priority, intent, tags, ended_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["session_id"],
                    item["call_date"],
                    item["call_time"],
                    item["created_at"],
                    item["name"],
                    item["phone"],
                    item["language"],
                    item["duration"],
                    item["about"],
                    item["conclusion"],
                    item["priority"],
                    item["intent"],
                    json.dumps(item["tags"], ensure_ascii=False),
                    item["ended_reason"],
                ),
            )
        conn.commit()


# Initialize table and seed demo capsules automatically on import
init_db()
seed_sample_calls_if_empty()