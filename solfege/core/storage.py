"""Persistance locale (SQLite) : séances, réponses note par note, réglages."""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta
from typing import Any, Optional

from .exercise import SessionSummary

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    started_at TEXT NOT NULL,
    day TEXT NOT NULL,
    mode TEXT NOT NULL,
    config TEXT NOT NULL,
    duration_s REAL NOT NULL,
    answered INTEGER NOT NULL,
    correct INTEGER NOT NULL,
    errors INTEGER NOT NULL,
    score INTEGER NOT NULL,
    avg_response_ms REAL,
    end_reason TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_day ON sessions(day);
CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    day TEXT NOT NULL,
    clef TEXT NOT NULL,
    step INTEGER NOT NULL,
    correct INTEGER NOT NULL,
    response_ms REAL,
    wrong_given INTEGER,
    task TEXT NOT NULL DEFAULT 'read'
);
CREATE INDEX IF NOT EXISTS answers_note ON answers(clef, step);
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS scores (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    job_id TEXT,
    error TEXT,
    progress TEXT,
    score_file TEXT,
    has_mscz INTEGER NOT NULL DEFAULT 0,
    measures INTEGER,
    tempo INTEGER,
    has_audio INTEGER NOT NULL DEFAULT 0,
    audio_status TEXT,
    audio_job TEXT,
    audio_error TEXT,
    audio_tempo INTEGER
);
"""


class Storage:
    def __init__(self, path: str = ":memory:"):
        self.path = path
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)
        self._migrate()

    def _migrate(self):
        columns = {r["name"] for r in self.db.execute("PRAGMA table_info(answers)")}
        if "task" not in columns:  # bases créées avant l'exercice d'écriture
            with self.db:
                self.db.execute("ALTER TABLE answers ADD COLUMN task TEXT NOT NULL DEFAULT 'read'")
        columns = {r["name"] for r in self.db.execute("PRAGMA table_info(scores)")}
        for name, decl in (("has_audio", "INTEGER NOT NULL DEFAULT 0"), ("audio_status", "TEXT"),
                           ("audio_job", "TEXT"), ("audio_error", "TEXT"),
                           ("audio_tempo", "INTEGER")):
            if name not in columns:  # bases créées avant l'audio MuseScore
                with self.db:
                    self.db.execute(f"ALTER TABLE scores ADD COLUMN {name} {decl}")

    def close(self):
        self.db.close()

    # ------------------------------------------------------------ réglages
    def get(self, key: str, default: Any = None) -> Any:
        row = self.db.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        return json.loads(row["value"]) if row else default

    def set(self, key: str, value: Any):
        with self.db:
            self.db.execute(
                "INSERT INTO kv(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, json.dumps(value)),
            )

    # ------------------------------------------------------------- séances
    def save_session(self, summary: SessionSummary, started_at: Optional[datetime] = None) -> int:
        started_at = started_at or datetime.now()
        day = started_at.date().isoformat()
        task = summary.config.get("task", "read")
        with self.db:
            cur = self.db.execute(
                "INSERT INTO sessions(started_at, day, mode, config, duration_s, answered, "
                "correct, errors, score, avg_response_ms, end_reason) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    started_at.isoformat(timespec="seconds"),
                    day,
                    summary.mode,
                    json.dumps(summary.config),
                    summary.duration_s,
                    summary.answered,
                    summary.correct,
                    summary.errors,
                    summary.score,
                    summary.avg_response_ms,
                    summary.end_reason,
                ),
            )
            session_id = cur.lastrowid
            self.db.executemany(
                "INSERT INTO answers(session_id, day, clef, step, correct, response_ms, "
                "wrong_given, task) VALUES (?,?,?,?,?,?,?,?)",
                [
                    (
                        session_id,
                        day,
                        q.clef,
                        q.note.step,
                        int(q.first_try_correct),
                        q.response_ms,
                        q.first_wrong,
                        task,
                    )
                    for q in summary.questions
                ],
            )
        return session_id

    def reset(self):
        with self.db:
            self.db.execute("DELETE FROM answers")
            self.db.execute("DELETE FROM sessions")

    # ---------------------------------------------------------- requêtes
    @staticmethod
    def _since(days: Optional[int], today: Optional[date] = None) -> str:
        if days is None:
            return "0000-00-00"
        today = today or date.today()
        return (today - timedelta(days=days - 1)).isoformat()

    def minutes_by_day(self) -> dict[str, float]:
        rows = self.db.execute(
            "SELECT day, SUM(duration_s) / 60.0 AS minutes FROM sessions GROUP BY day"
        )
        return {r["day"]: r["minutes"] for r in rows}

    def daily_series(self, days: Optional[int] = 30, today: Optional[date] = None) -> list[dict]:
        rows = self.db.execute(
            "SELECT day, SUM(duration_s) / 60.0 AS minutes, SUM(answered) AS answered, "
            "SUM(correct) AS correct, COUNT(*) AS sessions, "
            "SUM(avg_response_ms * correct) / NULLIF(SUM(CASE WHEN avg_response_ms "
            "IS NOT NULL THEN correct END), 0) AS avg_ms "
            "FROM sessions WHERE day >= ? GROUP BY day ORDER BY day",
            (self._since(days, today),),
        )
        out = []
        for r in rows:
            d = dict(r)
            d["accuracy"] = d["correct"] / d["answered"] if d["answered"] else None
            d["npm"] = d["correct"] / d["minutes"] if d["minutes"] else None
            out.append(d)
        return out

    def totals(self, days: Optional[int] = None, today: Optional[date] = None) -> dict:
        r = self.db.execute(
            "SELECT COUNT(*) AS sessions, COALESCE(SUM(duration_s), 0) / 60.0 AS minutes, "
            "COALESCE(SUM(answered), 0) AS answered, COALESCE(SUM(correct), 0) AS correct, "
            "SUM(avg_response_ms * correct) / NULLIF(SUM(CASE WHEN avg_response_ms "
            "IS NOT NULL THEN correct END), 0) AS avg_ms "
            "FROM sessions WHERE day >= ?",
            (self._since(days, today),),
        ).fetchone()
        d = dict(r)
        d["accuracy"] = d["correct"] / d["answered"] if d["answered"] else None
        return d

    def note_stats(
        self, clef: Optional[str] = None, days: Optional[int] = None, today: Optional[date] = None,
        task: Optional[str] = None,
    ) -> list[tuple[str, int, int, float, Optional[float]]]:
        """``(clef, step, tentatives, précision, temps moyen ms)`` par note."""
        sql = (
            "SELECT clef, step, COUNT(*) AS n, AVG(correct) AS acc, "
            "AVG(CASE WHEN correct THEN response_ms END) AS ms "
            "FROM answers WHERE day >= ?"
        )
        params: list[Any] = [self._since(days, today)]
        if clef:
            sql += " AND clef = ?"
            params.append(clef)
        if task:
            sql += " AND task = ?"
            params.append(task)
        sql += " GROUP BY clef, step"
        return [(r["clef"], r["step"], r["n"], r["acc"], r["ms"]) for r in self.db.execute(sql, params)]

    def recent_sessions(self, limit: int = 20) -> list[dict]:
        rows = self.db.execute(
            "SELECT * FROM sessions ORDER BY started_at DESC, id DESC LIMIT ?", (limit,)
        )
        out = []
        for r in rows:
            d = dict(r)
            d["config"] = json.loads(d["config"])
            out.append(d)
        return out

    def best_score(self, mode: str, **config_filters) -> Optional[int]:
        best = None
        for r in self.db.execute("SELECT score, config FROM sessions WHERE mode = ?", (mode,)):
            cfg = json.loads(r["config"])
            cfg.setdefault("task", "read")  # séances d'avant l'exercice d'écriture
            if all(cfg.get(k) == v for k, v in config_filters.items()):
                best = r["score"] if best is None else max(best, r["score"])
        return best
