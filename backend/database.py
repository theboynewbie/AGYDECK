import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import config


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    agy_conversation_id TEXT,
                    model TEXT DEFAULT '',
                    effort TEXT DEFAULT '',
                    pinned INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    thoughts TEXT DEFAULT '',
                    tool_events TEXT DEFAULT '[]',
                    usage_json TEXT DEFAULT '{}',
                    duration_seconds REAL DEFAULT 0,
                    status TEXT DEFAULT 'SUCCESS',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_messages_session
                ON messages(session_id, created_at);
                """
            )

    # --- Settings ---
    def get_settings(self) -> dict[str, Any]:
        defaults: dict[str, Any] = {
            "default_model": "",
            "default_effort": "",
            "sandbox": config.sandbox,
            "timeout_seconds": config.timeout_seconds,
            "workspace": str(config.workspace),
        }
        with self._conn() as conn:
            rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
        for row in rows:
            try:
                defaults[row["key"]] = json.loads(row["value"])
            except json.JSONDecodeError:
                defaults[row["key"]] = row["value"]
        return defaults

    def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        allowed = {"default_model", "default_effort", "sandbox", "timeout_seconds", "workspace"}
        with self._conn() as conn:
            for key, value in updates.items():
                if key not in allowed:
                    continue
                conn.execute(
                    """
                    INSERT INTO app_settings (key, value)
                    VALUES (?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value
                    """,
                    (key, json.dumps(value)),
                )
        return self.get_settings()

    # --- Sessions ---
    def list_sessions(self, query: str = "") -> list[dict[str, Any]]:
        with self._conn() as conn:
            if query.strip():
                like = f"%{query.strip()}%"
                rows = conn.execute(
                    """
                    SELECT s.*,
                           (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count
                    FROM sessions s
                    WHERE s.title LIKE ?
                    ORDER BY s.pinned DESC, s.updated_at DESC
                    """,
                    (like,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT s.*,
                           (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count
                    FROM sessions s
                    ORDER BY s.pinned DESC, s.updated_at DESC
                    """
                ).fetchall()
        return [dict(r) for r in rows]

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT s.*,
                       (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count
                FROM sessions s
                WHERE s.id = ?
                """,
                (session_id,),
            ).fetchone()
        return dict(row) if row else None

    def create_session(
        self,
        title: str = "New Session",
        model: str = "",
        effort: str = "",
    ) -> dict[str, Any]:
        now = _utc_now()
        session_id = str(uuid.uuid4())
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO sessions (id, title, agy_conversation_id, model, effort, pinned, created_at, updated_at)
                VALUES (?, ?, NULL, ?, ?, 0, ?, ?)
                """,
                (session_id, title.strip() or "New Session", model, effort, now, now),
            )
        return self.get_session(session_id)  # type: ignore[return-value]

    def update_session(
        self,
        session_id: str,
        title: str | None = None,
        pinned: bool | None = None,
        model: str | None = None,
        effort: str | None = None,
        agy_conversation_id: str | None = None,
    ) -> dict[str, Any] | None:
        existing = self.get_session(session_id)
        if not existing:
            return None
        new_title = title.strip() if title is not None else existing["title"]
        new_pinned = int(pinned) if pinned is not None else existing["pinned"]
        new_model = model if model is not None else existing["model"]
        new_effort = effort if effort is not None else existing["effort"]
        new_conv = (
            agy_conversation_id
            if agy_conversation_id is not None
            else existing["agy_conversation_id"]
        )
        with self._conn() as conn:
            conn.execute(
                """
                UPDATE sessions
                SET title = ?, pinned = ?, model = ?, effort = ?, agy_conversation_id = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_title, new_pinned, new_model, new_effort, new_conv, _utc_now(), session_id),
            )
        return self.get_session(session_id)

    def delete_session(self, session_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        return cur.rowcount > 0

    # --- Messages ---
    def list_messages(self, session_id: str) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT * FROM messages
                WHERE session_id = ?
                ORDER BY created_at ASC
                """,
                (session_id,),
            ).fetchall()
        result: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            try:
                item["tool_events"] = json.loads(item.get("tool_events") or "[]")
            except json.JSONDecodeError:
                item["tool_events"] = []
            try:
                item["usage"] = json.loads(item.get("usage_json") or "{}")
            except json.JSONDecodeError:
                item["usage"] = {}
            item.pop("usage_json", None)
            result.append(item)
        return result

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        thoughts: str = "",
        tool_events: list[dict[str, Any]] | None = None,
        usage: dict[str, Any] | None = None,
        duration_seconds: float = 0.0,
        status: str = "SUCCESS",
    ) -> dict[str, Any]:
        msg_id = str(uuid.uuid4())
        now = _utc_now()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO messages (
                    id, session_id, role, content, thoughts, tool_events,
                    usage_json, duration_seconds, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    msg_id,
                    session_id,
                    role,
                    content,
                    thoughts,
                    json.dumps(tool_events or []),
                    json.dumps(usage or {}),
                    duration_seconds,
                    status,
                    now,
                ),
            )
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE id = ?",
                (now, session_id),
            )
        return {
            "id": msg_id,
            "session_id": session_id,
            "role": role,
            "content": content,
            "thoughts": thoughts,
            "tool_events": tool_events or [],
            "usage": usage or {},
            "duration_seconds": duration_seconds,
            "status": status,
            "created_at": now,
        }

    # --- Real usage summary ---
    def get_usage_stats(self) -> dict[str, Any]:
        with self._conn() as conn:
            sessions_count = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            messages_count = conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            rows = conn.execute(
                "SELECT usage_json, duration_seconds FROM messages WHERE role = 'assistant'"
            ).fetchall()

        total_input = 0
        total_output = 0
        total_thinking = 0
        total_tokens = 0
        total_duration = 0.0
        assistant_turns = len(rows)

        for r in rows:
            total_duration += float(r["duration_seconds"] or 0.0)
            try:
                u = json.loads(r["usage_json"] or "{}")
            except json.JSONDecodeError:
                u = {}
            total_input += int(u.get("input_tokens") or 0)
            total_output += int(u.get("output_tokens") or 0)
            total_thinking += int(u.get("thinking_tokens") or 0)
            total_tokens += int(u.get("total_tokens") or 0)

        avg_duration = round(total_duration / assistant_turns, 2) if assistant_turns else 0.0
        return {
            "sessions_count": sessions_count,
            "messages_count": messages_count,
            "assistant_turns": assistant_turns,
            "input_tokens": total_input,
            "output_tokens": total_output,
            "thinking_tokens": total_thinking,
            "total_tokens": total_tokens,
            "avg_duration_seconds": avg_duration,
        }


db = Database(config.db_path)
