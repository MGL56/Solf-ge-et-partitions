"""Persistance locale (SQLite) : séances, réponses note par note, réglages."""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta
from typing import Any, Optional

from .exercise import NOTES, READ, SessionSummary
from .practice import PRACTICE_MODES

SOLFEGE = "solfege"  # séances qui ne sont pas du travail au piano

# Au rythme, ``avg_response_ms`` est un écart avec le temps, pas un temps de réponse.
AVG_MS = ("SUM(CASE WHEN mode <> 'rhythm' THEN avg_response_ms * correct END) / "
          "NULLIF(SUM(CASE WHEN mode <> 'rhythm' AND avg_response_ms IS NOT NULL "
          "THEN correct END), 0)")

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
    task TEXT NOT NULL DEFAULT 'read',
    note_alter INTEGER NOT NULL DEFAULT 0,
    wrong_alter INTEGER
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
    audio_tempo INTEGER,
    origin TEXT,
    level INTEGER,
    per_line INTEGER,
    pedal INTEGER
);
CREATE TABLE IF NOT EXISTS scale_log (
    id INTEGER PRIMARY KEY,
    day TEXT NOT NULL,
    item TEXT NOT NULL,
    hands TEXT NOT NULL,
    octaves INTEGER NOT NULL,
    bpm INTEGER NOT NULL,
    rating INTEGER NOT NULL,
    duration_s REAL NOT NULL,
    due TEXT NOT NULL,
    interval_days INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS scale_log_item ON scale_log(item);
CREATE TABLE IF NOT EXISTS pieces (
    score_id INTEGER PRIMARY KEY REFERENCES scores(id) ON DELETE CASCADE,
    target_bpm INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    hands TEXT
);
CREATE TABLE IF NOT EXISTS passages (
    id INTEGER PRIMARY KEY,
    score_id INTEGER NOT NULL REFERENCES pieces(score_id) ON DELETE CASCADE,
    first INTEGER NOT NULL,
    last INTEGER NOT NULL,
    name TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS passage_hands (
    passage_id INTEGER NOT NULL REFERENCES passages(id) ON DELETE CASCADE,
    hand TEXT NOT NULL,
    status INTEGER NOT NULL,
    bpm INTEGER NOT NULL,
    due TEXT NOT NULL,
    interval_days INTEGER NOT NULL,
    PRIMARY KEY (passage_id, hand)
);
CREATE TABLE IF NOT EXISTS passage_log (
    id INTEGER PRIMARY KEY,
    passage_id INTEGER NOT NULL REFERENCES passages(id) ON DELETE CASCADE,
    day TEXT NOT NULL,
    status INTEGER NOT NULL,
    bpm INTEGER NOT NULL,
    rating INTEGER NOT NULL,
    duration_s REAL NOT NULL,
    hand TEXT NOT NULL DEFAULT 'both'
);
CREATE TABLE IF NOT EXISTS piece_log (
    id INTEGER PRIMARY KEY,
    score_id INTEGER NOT NULL REFERENCES pieces(score_id) ON DELETE CASCADE,
    passage_id INTEGER REFERENCES passages(id) ON DELETE SET NULL,
    day TEXT NOT NULL,
    hand TEXT NOT NULL,
    bpm INTEGER NOT NULL,
    rating INTEGER NOT NULL,
    duration_s REAL NOT NULL,
    notes INTEGER NOT NULL DEFAULT 0,
    good INTEGER NOT NULL DEFAULT 0,
    progress REAL
);
CREATE INDEX IF NOT EXISTS piece_log_score ON piece_log(score_id, day);
"""


def average_accuracy(rows):
    """Précision sur toutes les réponses de ``note_stats`` ; ``None`` sans réponse."""
    total = sum(n for _, _, n, _, _ in rows)
    return sum(n * acc for _, _, n, acc, _ in rows) / total if total else None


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
        for name, decl in (("note_alter", "INTEGER NOT NULL DEFAULT 0"), ("wrong_alter", "INTEGER")):
            if name not in columns:  # bases créées avant les altérations
                with self.db:
                    self.db.execute(f"ALTER TABLE answers ADD COLUMN {name} {decl}")
        columns = {r["name"] for r in self.db.execute("PRAGMA table_info(scores)")}
        for name, decl in (("has_audio", "INTEGER NOT NULL DEFAULT 0"), ("audio_status", "TEXT"),
                           ("audio_job", "TEXT"), ("audio_error", "TEXT"),
                           ("audio_tempo", "INTEGER"), ("origin", "TEXT"),
                           ("level", "INTEGER"), ("per_line", "INTEGER"),
                           ("pedal", "INTEGER")):
            if name not in columns:  # bases créées avant l'audio MuseScore, puis avant ``origin``, ``level``…
                with self.db:
                    self.db.execute(f"ALTER TABLE scores ADD COLUMN {name} {decl}")
        self._migrate_passages()
        self._migrate_piece_log()

    def _migrate_passages(self):
        """Bases créées avant le suivi par main : l'étape unique d'un passage (1 mains
        séparées, 2 mains ensemble, 3 au tempo) devient l'avancement des mains concernées."""
        columns = {r["name"] for r in self.db.execute("PRAGMA table_info(passage_log)")}
        if "hand" in columns:
            return
        with self.db:
            self.db.execute("BEGIN")
            self.db.execute("ALTER TABLE pieces ADD COLUMN hands TEXT")
            for hand, old in (("left", "< 2"), ("right", "< 2"), ("both", ">= 2")):
                self.db.execute(
                    "INSERT INTO passage_hands(passage_id, hand, status, bpm, due, interval_days) "
                    "SELECT id, ?, CASE WHEN status = 3 THEN 2 ELSE 1 END, bpm, due, interval_days "
                    f"FROM passages WHERE due IS NOT NULL AND bpm IS NOT NULL AND status {old}",
                    (hand,))
            self.db.execute("ALTER TABLE passage_log ADD COLUMN hand TEXT NOT NULL DEFAULT 'both'")

    def _migrate_piece_log(self):
        """``passage_log`` disparaissait avec le découpage du morceau : ses séances passent dans
        ``piece_log``, qui la remplace."""
        if self.db.execute("SELECT 1 FROM piece_log LIMIT 1").fetchone():
            return
        with self.db:
            self.db.execute(
                "INSERT INTO piece_log(score_id, passage_id, day, hand, bpm, rating, duration_s) "
                "SELECT p.score_id, l.passage_id, l.day, l.hand, l.bpm, l.rating, l.duration_s "
                "FROM passage_log l JOIN passages p ON p.id = l.passage_id ORDER BY l.id")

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
        content = summary.config.get("content", "notes")
        if content != "notes":  # intervalles et accords : statistiques à part
            task = content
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
                "wrong_given, task, note_alter, wrong_alter) VALUES (?,?,?,?,?,?,?,?,?,?)",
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
                        q.note.alter,
                        q.first_wrong_alter,
                    )
                    for q in summary.questions
                ],
            )
        return session_id

    def reset(self):
        with self.db:
            self.db.execute("DELETE FROM answers")
            self.db.execute("DELETE FROM sessions")
            self.db.execute("DELETE FROM piece_log")
            self.db.execute("DELETE FROM passage_log")

    # ---------------------------------------------------------- requêtes
    @staticmethod
    def _since(days: Optional[int], today: Optional[date] = None) -> str:
        if days is None:
            return "0000-00-00"
        today = today or date.today()
        return (today - timedelta(days=days - 1)).isoformat()

    @staticmethod
    def _kind(kind: Optional[str]) -> tuple[str, tuple]:
        """Filtre SQL : ``SOLFEGE``, un des ``PRACTICE_MODES``, ou ``None`` pour tout."""
        if kind is None:
            return "", ()
        if kind == SOLFEGE:
            return f" AND mode NOT IN ({','.join('?' * len(PRACTICE_MODES))})", PRACTICE_MODES
        return " AND mode = ?", (kind,)

    def minutes_by_day(self, kind: Optional[str] = None) -> dict[str, float]:
        where, params = self._kind(kind)
        rows = self.db.execute(
            f"SELECT day, SUM(duration_s) / 60.0 AS minutes FROM sessions WHERE 1{where} "
            "GROUP BY day", params)
        return {r["day"]: r["minutes"] for r in rows}

    def daily_series(self, days: Optional[int] = 30, today: Optional[date] = None,
                     kind: Optional[str] = None) -> list[dict]:
        where, params = self._kind(kind)
        rows = self.db.execute(
            "SELECT day, SUM(duration_s) / 60.0 AS minutes, SUM(answered) AS answered, "
            "SUM(correct) AS correct, COUNT(*) AS sessions, "
            f"{AVG_MS} AS avg_ms "
            f"FROM sessions WHERE day >= ?{where} GROUP BY day ORDER BY day",
            (self._since(days, today), *params),
        )
        out = []
        for r in rows:
            d = dict(r)
            d["accuracy"] = d["correct"] / d["answered"] if d["answered"] else None
            d["npm"] = d["correct"] / d["minutes"] if d["minutes"] else None
            out.append(d)
        return out

    def totals(self, days: Optional[int] = None, today: Optional[date] = None,
               kind: Optional[str] = None) -> dict:
        where, params = self._kind(kind)
        r = self.db.execute(
            "SELECT COUNT(*) AS sessions, COALESCE(SUM(duration_s), 0) / 60.0 AS minutes, "
            "COALESCE(SUM(answered), 0) AS answered, COALESCE(SUM(correct), 0) AS correct, "
            f"{AVG_MS} AS avg_ms "
            f"FROM sessions WHERE day >= ?{where}",
            (self._since(days, today), *params),
        ).fetchone()
        d = dict(r)
        d["accuracy"] = d["correct"] / d["answered"] if d["answered"] else None
        return d

    def exercise_stats(self, days: Optional[int] = None, today: Optional[date] = None
                       ) -> dict[str, tuple[int, float]]:
        """``{exercice: (réponses, précision)}`` ; un exercice est un contenu (intervalles,
        accords, oreille) ou, pour les notes, une tâche (lecture, écriture, rythme)."""
        where, params = self._kind(SOLFEGE)
        counts: dict[str, list[int]] = {}
        for r in self.db.execute(
                f"SELECT config, answered, correct FROM sessions WHERE day >= ?{where}",
                (self._since(days, today), *params)):
            cfg = json.loads(r["config"])
            content = cfg.get("content", NOTES)
            total = counts.setdefault(cfg.get("task", READ) if content == NOTES else content, [0, 0])
            total[0] += r["answered"]
            total[1] += r["correct"]
        return {k: (n, good / n) for k, (n, good) in counts.items() if n}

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

    def answer_rows(
        self, task: Optional[str] = None, days: Optional[int] = None, today: Optional[date] = None,
        clef: Optional[str] = None,
    ) -> list[tuple]:
        """Réponses détaillées : ``(clef, step, day, correct, response_ms, wrong_given, task,
        alter, wrong_alter)``."""
        sql = ("SELECT clef, step, day, correct, response_ms, wrong_given, task, note_alter, "
               "COALESCE(wrong_alter, 0) "
               "FROM answers WHERE day >= ?")
        params: list[Any] = [self._since(days, today)]
        if task:
            sql += " AND task = ?"
            params.append(task)
        if clef:
            sql += " AND clef = ?"
            params.append(clef)
        return [tuple(r) for r in self.db.execute(sql, params)]

    def recent_sessions(self, limit: int = 20, kind: Optional[str] = None) -> list[dict]:
        where, params = self._kind(kind)
        rows = self.db.execute(
            f"SELECT * FROM sessions WHERE 1{where} ORDER BY started_at DESC, id DESC LIMIT ?",
            (*params, limit),
        )
        out = []
        for r in rows:
            d = dict(r)
            d["config"] = json.loads(d["config"])
            out.append(d)
        return out

    def sessions_of(self, *modes: str) -> list[dict]:
        """Résultats des séances de ces modes, dans l'ordre."""
        marks = ",".join("?" * len(modes))
        return [{**dict(r), "config": json.loads(r["config"])} for r in self.db.execute(
            "SELECT mode, config, duration_s, answered, correct, errors, score, avg_response_ms, "
            "end_reason FROM sessions "
            f"WHERE mode IN ({marks}) ORDER BY id", modes)]

    def best_score(self, mode: str, **config_filters) -> Optional[int]:
        best = None
        for r in self.db.execute("SELECT score, config FROM sessions WHERE mode = ?", (mode,)):
            cfg = json.loads(r["config"])
            cfg.setdefault("task", "read")  # séances d'avant l'exercice d'écriture
            if all(cfg.get(k) == v for k, v in config_filters.items()):
                best = r["score"] if best is None else max(best, r["score"])
        return best
