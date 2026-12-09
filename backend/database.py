import json
import secrets
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .auth import hash_password
from .config import config


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _public_user(row: sqlite3.Row | dict[str, Any] | None) -> dict[str, Any] | None:
    if not row:
        return None
    d = dict(row)
    d.pop("password_hash", None)
    d["is_active"] = bool(d.get("is_active", 1))
    return d


class Database:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._ensure_admin_seed()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 5000;")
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
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA synchronous = NORMAL;")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT,
                    email TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    password_hash TEXT DEFAULT '',
                    google_sub TEXT UNIQUE,
                    role TEXT NOT NULL DEFAULT 'user',
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT,
                    title TEXT NOT NULL,
                    agy_conversation_id TEXT,
                    model TEXT DEFAULT '',
                    effort TEXT DEFAULT '',
                    pinned INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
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

                CREATE TABLE IF NOT EXISTS revoked_tokens (
                    jti TEXT PRIMARY KEY,
                    exp INTEGER NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_messages_session
                ON messages(session_id, created_at);
                """
            )
            # Safe migration for existing databases without sessions.user_id or users.username
            user_cols = {row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
            if "username" not in user_cols:
                conn.execute("ALTER TABLE users ADD COLUMN username TEXT")
            missing_un = conn.execute("SELECT id, email FROM users WHERE username IS NULL OR username = ''").fetchall()
            for row in missing_un:
                base_un = self._slugify_username(row["email"].split("@")[0])
                unique_un = self._next_unique_username(conn, base_un)
                conn.execute("UPDATE users SET username = ? WHERE id = ?", (unique_un, row["id"]))
            conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(LOWER(username))")

            cols = {row["name"] for row in conn.execute("PRAGMA table_info(sessions)").fetchall()}
            if "user_id" not in cols:
                conn.execute("ALTER TABLE sessions ADD COLUMN user_id TEXT")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id, updated_at)")

            msg_cols = {row["name"] for row in conn.execute("PRAGMA table_info(messages)").fetchall()}
            if "model_alias" not in msg_cols:
                conn.execute("ALTER TABLE messages ADD COLUMN model_alias TEXT DEFAULT ''")
            if "attachments_json" not in msg_cols:
                conn.execute("ALTER TABLE messages ADD COLUMN attachments_json TEXT DEFAULT '[]'")

    def _slugify_username(self, raw: str) -> str:
        cleaned = "".join(c if c.isalnum() or c in "._-" else "" for c in raw.strip().lower())
        return cleaned[:24] if len(cleaned) >= 3 else f"user{secrets.token_hex(3)}"

    def _next_unique_username(self, conn: sqlite3.Connection, base: str, exclude_user_id: str | None = None) -> str:
        candidate = base
        idx = 1
        while True:
            if exclude_user_id:
                row = conn.execute(
                    "SELECT id FROM users WHERE LOWER(username) = LOWER(?) AND id != ?",
                    (candidate, exclude_user_id),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT id FROM users WHERE LOWER(username) = LOWER(?)",
                    (candidate,),
                ).fetchone()
            if not row:
                return candidate
            candidate = f"{base[:20]}{idx}"
            idx += 1

    def _ensure_admin_seed(self) -> None:
        if not config.admin_email or not config.admin_password:
            return
        existing = self.get_user_by_email(config.admin_email, include_secret=True)
        if existing:
            return
        now = _utc_now()
        admin_id = str(uuid.uuid4())
        with self._conn() as conn:
            admin_un = self._next_unique_username(conn, self._slugify_username(config.admin_email.split("@")[0]))
            conn.execute(
                """
                INSERT INTO users (id, username, email, name, password_hash, google_sub, role, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, NULL, 'admin', 1, ?)
                """,
                (
                    admin_id,
                    admin_un,
                    config.admin_email,
                    config.admin_name or "Administrator",
                    hash_password(config.admin_password),
                    now,
                ),
            )
            # Claim any legacy orphan sessions created before auth was enabled
            conn.execute("UPDATE sessions SET user_id = ? WHERE user_id IS NULL", (admin_id,))

    def get_jwt_secret(self) -> str:
        if config.jwt_secret:
            return config.jwt_secret
        with self._conn() as conn:
            row = conn.execute("SELECT value FROM app_settings WHERE key = '_jwt_secret'").fetchone()
            if row:
                try:
                    return str(json.loads(row["value"]))
                except json.JSONDecodeError:
                    return str(row["value"])
            generated = secrets.token_hex(32)
            conn.execute(
                "INSERT INTO app_settings (key, value) VALUES ('_jwt_secret', ?)",
                (json.dumps(generated),),
            )
            return generated

    # --- Users ---
    def get_user_by_id(self, user_id: str, include_secret: bool = False) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            return None
        if include_secret:
            d = dict(row)
            d["is_active"] = bool(d.get("is_active", 1))
            return d
        d = _public_user(row)
        if d is not None:
            d["has_password"] = bool(row["password_hash"])
        return d

    def get_user_by_email(self, email: str, include_secret: bool = False) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = LOWER(?)",
                (email.strip(),),
            ).fetchone()
        if not row:
            return None
        if include_secret:
            d = dict(row)
            d["is_active"] = bool(d.get("is_active", 1))
            return d
        return _public_user(row)

    def get_user_by_identifier(self, identifier: str, include_secret: bool = False) -> dict[str, Any] | None:
        clean = identifier.strip()
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = LOWER(?) OR LOWER(username) = LOWER(?)",
                (clean, clean),
            ).fetchone()
        if not row:
            return None
        if include_secret:
            d = dict(row)
            d["is_active"] = bool(d.get("is_active", 1))
            return d
        return _public_user(row)

    def create_user(
        self,
        email: str,
        name: str,
        password: str,
        username: str = "",
        role: str = "user",
    ) -> dict[str, Any]:
        # Self-registration always passes role="user"
        user_id = str(uuid.uuid4())
        now = _utc_now()
        clean_email = email.strip().lower()
        clean_name = name.strip() or clean_email.split("@")[0]
        with self._conn() as conn:
            if username.strip():
                chosen_un = self._slugify_username(username)
                exists = conn.execute(
                    "SELECT id FROM users WHERE LOWER(username) = LOWER(?)",
                    (chosen_un,),
                ).fetchone()
                if exists:
                    raise ValueError("Username sudah dipakai.")
            else:
                chosen_un = self._next_unique_username(conn, self._slugify_username(clean_email.split("@")[0]))
            conn.execute(
                """
                INSERT INTO users (id, username, email, name, password_hash, google_sub, role, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, NULL, ?, 1, ?)
                """,
                (user_id, chosen_un, clean_email, clean_name, hash_password(password), role, now),
            )
        return self.get_user_by_id(user_id)  # type: ignore[return-value]

    def upsert_google_user(self, google_sub: str, email: str, name: str) -> dict[str, Any]:
        clean_email = email.strip().lower()
        clean_name = name.strip() or clean_email.split("@")[0]
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE google_sub = ?", (google_sub,)).fetchone()
            if row:
                return _public_user(row)  # type: ignore[return-value]

            existing_email = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = LOWER(?)",
                (clean_email,),
            ).fetchone()
            if existing_email:
                conn.execute(
                    "UPDATE users SET google_sub = ? WHERE id = ?",
                    (google_sub, existing_email["id"]),
                )
                updated = conn.execute("SELECT * FROM users WHERE id = ?", (existing_email["id"],)).fetchone()
                return _public_user(updated)  # type: ignore[return-value]

            # Brand new Google registration -> always role='user'
            user_id = str(uuid.uuid4())
            now = _utc_now()
            chosen_un = self._next_unique_username(conn, self._slugify_username(clean_email.split("@")[0]))
            conn.execute(
                """
                INSERT INTO users (id, username, email, name, password_hash, google_sub, role, is_active, created_at)
                VALUES (?, ?, ?, ?, '', ?, 'user', 1, ?)
                """,
                (user_id, chosen_un, clean_email, clean_name, google_sub, now),
            )
            created = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return _public_user(created)  # type: ignore[return-value]

    def list_users(self) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT u.id, u.username, u.email, u.name, u.google_sub, u.role, u.is_active, u.created_at,
                       (SELECT COUNT(*) FROM sessions s WHERE s.user_id = u.id) AS session_count
                FROM users u
                ORDER BY CASE u.role WHEN 'admin' THEN 0 ELSE 1 END, u.created_at DESC
                """
            ).fetchall()
        result: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["is_active"] = bool(item["is_active"])
            item["auth_provider"] = "Google" if item.get("google_sub") else "Email"
            item.pop("google_sub", None)
            result.append(item)
        return result

    def update_user_profile(
        self,
        user_id: str,
        name: str | None = None,
        username: str | None = None,
        email: str | None = None,
        role: str | None = None,
        is_active: bool | None = None,
    ) -> dict[str, Any] | None:
        existing = self.get_user_by_id(user_id)
        if not existing:
            return None
        new_name = name.strip() if name is not None and name.strip() else existing["name"]
        new_username = existing["username"]
        new_email = existing["email"]
        new_role = role if role in {"admin", "user"} else existing["role"]
        new_active = int(is_active) if is_active is not None else int(existing["is_active"])

        with self._conn() as conn:
            if username is not None:
                clean_un = username.strip().lower()
                if len(clean_un) < 3 or len(clean_un) > 32 or not all(c.isalnum() or c in "._-" for c in clean_un):
                    raise ValueError("Username harus 3-32 karakter (huruf, angka, titik, garis bawah, atau tanda hubung).")
                dup_un = conn.execute(
                    "SELECT id FROM users WHERE LOWER(username) = LOWER(?) AND id != ?",
                    (clean_un, user_id),
                ).fetchone()
                if dup_un:
                    raise ValueError("Username sudah digunakan akun lain.")
                new_username = clean_un

            if email is not None:
                clean_em = email.strip().lower()
                if "@" not in clean_em or "." not in clean_em.split("@")[-1]:
                    raise ValueError("Format email tidak valid.")
                dup_em = conn.execute(
                    "SELECT id FROM users WHERE LOWER(email) = LOWER(?) AND id != ?",
                    (clean_em, user_id),
                ).fetchone()
                if dup_em:
                    raise ValueError("Email sudah digunakan akun lain.")
                new_email = clean_em

            conn.execute(
                """
                UPDATE users
                SET name = ?, username = ?, email = ?, role = ?, is_active = ?
                WHERE id = ?
                """,
                (new_name, new_username, new_email, new_role, new_active, user_id),
            )
        return self.get_user_by_id(user_id)

    def update_user_password(self, user_id: str, new_password: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (hash_password(new_password), user_id),
            )
        return cur.rowcount > 0

    def delete_user(self, user_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        return cur.rowcount > 0

    # --- Settings ---
    def get_settings(self) -> dict[str, Any]:
        defaults: dict[str, Any] = {
            "default_model": "swift",
            "default_effort": "medium",
            "sandbox": config.sandbox,
            "timeout_seconds": config.timeout_seconds,
            "daily_user_limit": 50,
            "workspace": str(config.workspace),
        }
        with self._conn() as conn:
            rows = conn.execute("SELECT key, value FROM app_settings WHERE key NOT LIKE '\\_%' ESCAPE '\\'").fetchall()
        for row in rows:
            try:
                defaults[row["key"]] = json.loads(row["value"])
            except json.JSONDecodeError:
                defaults[row["key"]] = row["value"]
        return defaults

    def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        allowed = {"default_model", "default_effort", "sandbox", "timeout_seconds", "daily_user_limit", "workspace"}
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

    # --- Sessions (scoped per user_id) ---
    def list_sessions(self, user_id: str, query: str = "") -> list[dict[str, Any]]:
        with self._conn() as conn:
            if query.strip():
                like = f"%{query.strip()}%"
                rows = conn.execute(
                    """
                    SELECT s.*,
                           (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count
                    FROM sessions s
                    WHERE s.user_id = ? AND s.title LIKE ?
                    ORDER BY s.pinned DESC, s.updated_at DESC
                    """,
                    (user_id, like),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT s.*,
                           (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count
                    FROM sessions s
                    WHERE s.user_id = ?
                    ORDER BY s.pinned DESC, s.updated_at DESC
                    """,
                    (user_id,),
                ).fetchall()
        return [dict(r) for r in rows]

    def get_session(self, session_id: str, user_id: str | None = None) -> dict[str, Any] | None:
        with self._conn() as conn:
            if user_id is not None:
                row = conn.execute(
                    """
                    SELECT s.*,
                           (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count
                    FROM sessions s
                    WHERE s.id = ? AND s.user_id = ?
                    """,
                    (session_id, user_id),
                ).fetchone()
            else:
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
        user_id: str,
        title: str = "New Session",
        model: str = "",
        effort: str = "",
    ) -> dict[str, Any]:
        now = _utc_now()
        session_id = str(uuid.uuid4())
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO sessions (id, user_id, title, agy_conversation_id, model, effort, pinned, created_at, updated_at)
                VALUES (?, ?, ?, NULL, ?, ?, 0, ?, ?)
                """,
                (session_id, user_id, title.strip() or "New Session", model, effort, now, now),
            )
        return self.get_session(session_id, user_id=user_id)  # type: ignore[return-value]

    def update_session(
        self,
        session_id: str,
        user_id: str | None = None,
        title: str | None = None,
        pinned: bool | None = None,
        model: str | None = None,
        effort: str | None = None,
        agy_conversation_id: str | None = None,
    ) -> dict[str, Any] | None:
        existing = self.get_session(session_id, user_id=user_id)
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
        return self.get_session(session_id, user_id=user_id)

    def delete_session(self, session_id: str, user_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM sessions WHERE id = ? AND user_id = ?", (session_id, user_id))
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
            try:
                item["attachments"] = json.loads(item.get("attachments_json") or "[]")
            except json.JSONDecodeError:
                item["attachments"] = []
            item.pop("usage_json", None)
            item.pop("attachments_json", None)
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
        model_alias: str = "",
        attachments: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        msg_id = str(uuid.uuid4())
        now = _utc_now()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO messages (
                    id, session_id, role, content, thoughts, tool_events,
                    usage_json, duration_seconds, status, created_at, model_alias, attachments_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                    model_alias,
                    json.dumps(attachments or []),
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
            "model_alias": model_alias,
            "attachments": attachments or [],
        }

    def get_per_model_usage(self) -> dict[str, dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT m.model_alias, s.model AS session_model, m.usage_json, m.duration_seconds, m.created_at
                FROM messages m
                LEFT JOIN sessions s ON s.id = m.session_id
                WHERE m.role = 'assistant'
                """
            ).fetchall()

        known_aliases = {"swift", "fox", "falcon", "wolf", "panther", "orca"}
        stats: dict[str, dict[str, Any]] = {}
        for r in rows:
            raw_alias = (r["model_alias"] or r["session_model"] or "swift").strip().lower()
            alias = raw_alias if raw_alias in known_aliases else "swift"
            entry = stats.setdefault(
                alias,
                {
                    "turns": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "thinking_tokens": 0,
                    "total_tokens": 0,
                    "last_used_at": None,
                },
            )
            entry["turns"] += 1
            try:
                u = json.loads(r["usage_json"] or "{}")
            except json.JSONDecodeError:
                u = {}
            entry["input_tokens"] += int(u.get("input_tokens") or 0)
            entry["output_tokens"] += int(u.get("output_tokens") or 0)
            entry["thinking_tokens"] += int(u.get("thinking_tokens") or 0)
            entry["total_tokens"] += int(u.get("total_tokens") or 0)
            ts = r["created_at"]
            if ts and (not entry["last_used_at"] or ts > entry["last_used_at"]):
                entry["last_used_at"] = ts
        return stats

    def count_user_prompts_today(self, user_id: str) -> int:
        today_prefix = datetime.now(timezone.utc).date().isoformat()
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*)
                FROM messages m
                JOIN sessions s ON s.id = m.session_id
                WHERE s.user_id = ? AND m.role = 'user' AND m.created_at LIKE ?
                """,
                (user_id, f"{today_prefix}%"),
            ).fetchone()
        return int(row[0]) if row else 0

    # --- Real usage summary ---
    def get_usage_stats(self) -> dict[str, Any]:
        with self._conn() as conn:
            users_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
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
            "users_count": users_count,
            "sessions_count": sessions_count,
            "messages_count": messages_count,
            "assistant_turns": assistant_turns,
            "input_tokens": total_input,
            "output_tokens": total_output,
            "thinking_tokens": total_thinking,
            "total_tokens": total_tokens,
            "avg_duration_seconds": avg_duration,
        }

    def revoke_token(self, jti: str, exp: int) -> None:
        if not jti:
            return
        now_ts = int(datetime.now(timezone.utc).timestamp())
        with self._conn() as conn:
            conn.execute("DELETE FROM revoked_tokens WHERE exp < ?", (now_ts,))
            conn.execute(
                "INSERT OR IGNORE INTO revoked_tokens (jti, exp) VALUES (?, ?)",
                (jti, int(exp)),
            )

    def is_token_revoked(self, jti: str | None) -> bool:
        if not jti:
            return False
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM revoked_tokens WHERE jti = ?",
                (jti,),
            ).fetchone()
            return row is not None


db = Database(config.db_path)
