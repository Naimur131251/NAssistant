"""Local SQLite storage for NAssistant notes and command log. No network, no telemetry."""
import sqlite3
import threading
from datetime import datetime
from pathlib import Path


class Storage:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock, self._conn:
            self._conn.execute(
                """CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )"""
            )
            self._conn.execute(
                """CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    text TEXT NOT NULL,
                    due_at REAL NOT NULL,
                    created_at TEXT NOT NULL,
                    done INTEGER NOT NULL DEFAULT 0
                )"""
            )
            self._conn.execute(
                """CREATE TABLE IF NOT EXISTS command_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    command TEXT NOT NULL,
                    level TEXT NOT NULL,
                    result TEXT NOT NULL
                )"""
            )

    @staticmethod
    def _now():
        return datetime.now().isoformat(timespec="seconds")

    def add_note(self, text):
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO notes (text, created_at) VALUES (?, ?)", (text, self._now())
            )
            return cur.lastrowid

    def list_notes(self, limit=50):
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, text, created_at FROM notes ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def log(self, command, level, result):
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO command_log (created_at, command, level, result) VALUES (?, ?, ?, ?)",
                (self._now(), command, level, result),
            )

    def list_logs(self, limit=50):
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, created_at, command, level, result FROM command_log "
                "ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    # -- reminders (Phase 4) -------------------------------------------
    def add_reminder(self, text, due_at):
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO reminders (text, due_at, created_at) VALUES (?, ?, ?)",
                (text, float(due_at), self._now()),
            )
            return cur.lastrowid

    def list_reminders(self, pending_only=True):
        query = "SELECT id, text, due_at, created_at, done FROM reminders"
        if pending_only:
            query += " WHERE done = 0"
        query += " ORDER BY due_at ASC"
        with self._lock:
            rows = self._conn.execute(query).fetchall()
        return [dict(r) for r in rows]

    def due_reminders(self, now):
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, text, due_at, created_at, done FROM reminders "
                "WHERE done = 0 AND due_at <= ? ORDER BY due_at ASC",
                (float(now),),
            ).fetchall()
        return [dict(r) for r in rows]

    def mark_reminder_done(self, reminder_id):
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE reminders SET done = 1 WHERE id = ?", (reminder_id,))

    def cancel_reminders(self):
        """Cancel all pending reminders; returns how many were cancelled."""
        with self._lock, self._conn:
            cur = self._conn.execute(
                "UPDATE reminders SET done = 1 WHERE done = 0")
            return cur.rowcount

    def close(self):
        with self._lock:
            self._conn.close()
