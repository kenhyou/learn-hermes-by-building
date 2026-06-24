"""SQLite session persistence - sessions + messages, WAL with DELETE fallback."""

import json
import random
import sqlite3
import threading
import time

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id                TEXT PRIMARY KEY,
    source            TEXT NOT NULL,
    model             TEXT,
    parent_session_id TEXT,
    started_at        REAL NOT NULL,
    FOREIGN KEY (parent_session_id) REFERENCES sessions(id)
);
CREATE TABLE IF NOT EXISTS messages (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   TEXT NOT NULL REFERENCES sessions(id),
    role         TEXT NOT NULL,
    content      TEXT,
    tool_call_id TEXT,
    tool_calls   TEXT,                 -- JSON-encoded list, or NULL
    timestamp    REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);
"""


def _enable_wal(conn: sqlite3.Connection) -> str:
    """Set journal_mode=WAL; fall back to DELETE on WAL-incompatible filesystem."""
    try:
        mode = conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        if str(mode).lower() == "wal":
            return "WAL"
    except sqlite3.OperationalError:
        pass
    conn.execute("PRAGMA journal_mode=DELETE")
    return "DELETE"


class SessionDB:
    """File-backed session + message store. One connection, guarded by a lock."""

    _WRITE_MAX_RETRIES = 5

    def __init__(self, path: str) -> None:
        self.path = path
        self._conn = sqlite3.connect(path, timeout=5.0, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self.journal_mode = _enable_wal(self._conn)
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def _execute_write(self, fn):
        """Run a write inside BEGIN IMMEDIATE; retry with jitter on lock contention."""
        last_err = None
        for attempt in range(self._WRITE_MAX_RETRIES):
            try:
                with self._lock:
                    self._conn.execute("BEGIN IMMEDIATE")
                    try:
                        result = fn(self._conn)
                        self._conn.commit()
                    except BaseException:
                        self._conn.rollback()
                        raise
                return result
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                if (
                    "locked" in msg or "busy" in msg
                ) and attempt < self._WRITE_MAX_RETRIES - 1:
                    last_err = exc
                    time.sleep(random.uniform(0.02, 0.15))
                    continue
                raise
        if last_err is not None:
            raise last_err

    def create_session(
        self, session_id, source="cli", model=None, parent_session_id=None
    ):
        """Insert a session row. parent_session_id wires future compression lineage."""

        def _w(conn):
            conn.execute(
                "INSERT INTO sessions (id, source, model, parent_session_id, started_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (session_id, source, model, parent_session_id, time.time()),
            )

        self._execute_write(_w)

    def add_message(self, session_id, msg):
        """Persist one history message (user/assistant/tool dict)."""

        def _w(conn):
            conn.execute(
                "INSERT INTO messages (session_id, role, content, tool_call_id, "
                "tool_calls, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    session_id,
                    msg.get("role"),
                    msg.get("content"),
                    msg.get("tool_call_id"),
                    json.dumps(msg["tool_calls"]) if msg.get("tool_calls") else None,
                    time.time(),
                ),
            )

        self._execute_write(_w)

    def _row_to_message(self, row):
        """Rebuild a history dict from a row (reverse of add_message)."""
        msg = {"role": row["role"], "content": row["content"]}
        if row["tool_calls"]:
            msg["tool_calls"] = json.loads(row["tool_calls"])
        if row["tool_call_id"]:
            msg["tool_call_id"] = row["tool_call_id"]
        return msg

    def load_messages(self, session_id):
        """Return a session's messages as history dicts, in insertion order."""
        rows = self._conn.execute(
            "SELECT role, content, tool_call_id, tool_calls FROM messages "
            "WHERE session_id = ? ORDER BY id",
            (session_id,),
        ).fetchall()
        return [self._row_to_message(r) for r in rows]

    def get_session(self, session_id):
        """Return the session row as a dict, or None if it doesn't exist."""
        row = self._conn.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        return dict(row) if row else None
