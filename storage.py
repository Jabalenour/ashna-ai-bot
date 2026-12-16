"""
storage.py — SQLite দিয়ে ইউজার সেটিংস ও চ্যাট মেমোরি সেভ করে।
Render-এ persistent disk লাগালে DB_PATH=/var/data/bot.db দিন।
"""
from __future__ import annotations

import os
import sqlite3
import threading
import time

_lock = threading.Lock()


class Storage:
    def __init__(self, path: str):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self.path = path
        with self._conn() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id   INTEGER PRIMARY KEY,
                    model     TEXT    DEFAULT 'gemini-2.5-flash',
                    style     TEXT    DEFAULT 'assistant',
                    created   REAL,
                    last_seen REAL
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id   INTEGER NOT NULL,
                    role      TEXT    NOT NULL,
                    text      TEXT    NOT NULL,
                    chat_id   INTEGER,
                    created   REAL
                );
                CREATE INDEX IF NOT EXISTS idx_msg_user ON messages(user_id, id);
                """
            )

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=20)
        conn.row_factory = sqlite3.Row
        return conn

    # ------------------------------------------------------------------ users
    def touch_user(self, user_id: int) -> None:
        now = time.time()
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO users(user_id, created, last_seen) VALUES(?,?,?) "
                "ON CONFLICT(user_id) DO UPDATE SET last_seen=excluded.last_seen",
                (user_id, now, now),
            )

    def get_prefs(self, user_id: int) -> dict:
        with self._conn() as c:
            row = c.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
        return dict(row) if row else {"model": "gemini-2.5-flash", "style": "assistant"}

    def set_pref(self, user_id: int, field: str, value: str) -> None:
        if field not in ("model", "style"):
            raise ValueError("bad field")
        self.touch_user(user_id)
        with _lock, self._conn() as c:
            c.execute(f"UPDATE users SET {field}=? WHERE user_id=?", (value, user_id))

    # --------------------------------------------------------------- messages
    def add_message(self, user_id: int, role: str, text: str, chat_id: int | None = None) -> None:
        with _lock, self._conn() as c:
            c.execute(
                "INSERT INTO messages(user_id, role, text, chat_id, created) VALUES(?,?,?,?,?)",
                (user_id, role, text, chat_id, time.time()),
            )

    def history(self, user_id: int, limit: int = 16) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT role, text FROM messages WHERE user_id=? ORDER BY id DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
        return [{"role": r["role"], "text": r["text"]} for r in reversed(rows)]

    def clear(self, user_id: int) -> int:
        with _lock, self._conn() as c:
            cur = c.execute("DELETE FROM messages WHERE user_id=?", (user_id,))
        return cur.rowcount
