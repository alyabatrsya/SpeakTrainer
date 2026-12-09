"""Tiny SQLite store for past assessments."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from backend.config import DB_PATH


def _conn():
    con = sqlite3.connect(DB_PATH)
    con.execute(
        """CREATE TABLE IF NOT EXISTS assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            transcript TEXT,
            model TEXT,
            threshold REAL,
            clarity REAL,
            n_words INTEGER,
            n_incorrect INTEGER,
            elapsed_s REAL,
            payload TEXT
        )"""
    )
    return con


def save_assessment(result: dict, transcript: str, source: str = "mic", audio_url: str | None = None) -> int:
    con = _conn()
    cur = con.execute(
        "INSERT INTO assessments (created_at, transcript, model, threshold, clarity, n_words, n_incorrect, elapsed_s, payload)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
            transcript,
            result.get("model"),
            result.get("threshold"),
            result.get("clarity"),
            result.get("n_scored"),
            result.get("n_incorrect"),
            result.get("elapsed_s"),
            json.dumps({"words": result.get("words"), "source": source, "audio_url": audio_url,
                        "config": result.get("config")}),
        ),
    )
    con.commit()
    rid = cur.lastrowid
    con.close()
    return rid


def list_assessments(limit: int = 40) -> list[dict]:
    con = _conn()
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT id, created_at, transcript, model, threshold, clarity, n_words, n_incorrect, elapsed_s"
        " FROM assessments ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    con.close()
    return [dict(r) for r in rows]


def get_assessment(rid: int) -> dict | None:
    con = _conn()
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT * FROM assessments WHERE id = ?", (rid,)).fetchone()
    con.close()
    if not row:
        return None
    data = dict(row)
    data["payload"] = json.loads(data["payload"] or "{}")
    return data