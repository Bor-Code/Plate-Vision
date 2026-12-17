from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
from collections import deque
from contextlib import closing, contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict

from plate_vision.utils.exceptions import DataIOError, InvalidInputError

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path

    from plate_vision.db.engine import DatabaseEngine

AuthRole = Literal["admin", "operator"]

ADMIN_PERMISSIONS: tuple[str, ...] = (
    "dashboard",
    "scan",
    "video",
    "camera",
    "parking",
    "operator_hub",
    "audit",
    "watchlist",
    "active_learning",
    "tools",
    "admin",
)

OPERATOR_PERMISSIONS: tuple[str, ...] = (
    "scan",
    "video",
    "camera",
    "parking",
    "operator_hub",
)

_PBKDF2_ITERATIONS = 120_000


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _hash_password(password: str, *, salt_hex: str | None = None) -> tuple[str, str]:
    salt = salt_hex if salt_hex is not None else secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        _PBKDF2_ITERATIONS,
    ).hex()
    return salt, digest


def _verify_password(password: str, *, salt_hex: str, password_hash: str) -> bool:
    _, candidate = _hash_password(password, salt_hex=salt_hex)
    return hmac.compare_digest(candidate, password_hash)


def _permissions_for_role(role: AuthRole) -> tuple[str, ...]:
    return ADMIN_PERMISSIONS if role == "admin" else OPERATOR_PERMISSIONS


class AuthUser(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    username: str
    role: AuthRole
    display_name: str
    permissions: tuple[str, ...]


class AuthAuditEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    timestamp_epoch_ms: int
    username: str
    event_type: str
    success: bool
    detail: str


class AuthUserRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    username: str
    role: AuthRole
    display_name: str
    is_active: bool
    created_at_ms: int


@dataclass
class _StoredUser:
    username: str
    role: AuthRole
    display_name: str
    salt_hex: str
    password_hash: str
    is_active: bool
    created_at_ms: int

    def to_auth_user(self) -> AuthUser:
        return AuthUser(
            username=self.username,
            role=self.role,
            display_name=self.display_name,
            permissions=_permissions_for_role(self.role),
        )

    def to_record(self) -> AuthUserRecord:
        return AuthUserRecord(
            username=self.username,
            role=self.role,
            display_name=self.display_name,
            is_active=self.is_active,
            created_at_ms=self.created_at_ms,
        )


@dataclass(frozen=True)
class _SessionRecord:
    user: AuthUser
    expires_at: float


class SessionManager:
    """Thread-safe session & user store with optional SQLite persistence."""

    def __init__(
        self,
        *,
        admin_username: str,
        admin_password: str,
        operator_username: str,
        operator_password: str,
        ttl_seconds: float = 43200.0,
        max_sessions: int = 1024,
        db_path: Path | None = None,
        max_failed_attempts: int = 5,
        lockout_seconds: float = 300.0,
        engine: DatabaseEngine | None = None,
    ) -> None:
        if ttl_seconds <= 0.0:
            msg = "ttl_seconds must be > 0.0"
            raise ValueError(msg)
        if max_sessions < 1:
            msg = "max_sessions must be >= 1"
            raise ValueError(msg)
        if max_failed_attempts < 1:
            msg = "max_failed_attempts must be >= 1"
            raise ValueError(msg)
        if lockout_seconds <= 0.0:
            msg = "lockout_seconds must be > 0.0"
            raise ValueError(msg)
        self.ttl_seconds = ttl_seconds
        self.max_sessions = max_sessions
        self.db_path = db_path
        self.engine = engine
        self.max_failed_attempts = max_failed_attempts
        self.lockout_seconds = lockout_seconds
        self._users: dict[str, _StoredUser] = {}
        self._sessions: dict[str, _SessionRecord] = {}
        self._lockouts: dict[str, tuple[int, float]] = {}
        self._audit_logs: deque[AuthAuditEvent] = deque(maxlen=500)
        self._lock = threading.Lock()

        now_ms = int(time.time() * 1000)
        if self.engine is not None or self.db_path is not None:
            self._init_and_load_db()

        self._ensure_seed_user(
            username=admin_username,
            password=admin_password,
            role="admin",
            display_name="Sistem Yöneticisi",
            created_at_ms=now_ms,
        )
        if operator_username.strip() != admin_username.strip():
            self._ensure_seed_user(
                username=operator_username,
                password=operator_password,
                role="operator",
                display_name="Saha Operatörü",
                created_at_ms=now_ms,
            )

    @property
    def _has_persistence(self) -> bool:
        return self.engine is not None or self.db_path is not None

    def _adapt_ddl(self, sql: str) -> str:
        return self.engine.adapt_ddl(sql) if self.engine is not None else sql

    def _adapt_sql(self, sql: str) -> str:
        return self.engine.adapt_sql(sql) if self.engine is not None else sql

    @contextmanager
    def _db_connection(self) -> Iterator[Any]:
        if self.engine is not None:
            with self.engine.connection() as conn:
                yield conn
            return
        if self.db_path is None:
            raise DataIOError("No persistence backend configured for SessionManager")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.db_path)) as conn:
            yield conn

    def _init_and_load_db(self) -> None:
        try:
            with self._db_connection() as conn:
                if self.engine is None:
                    conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute(
                    self._adapt_ddl(
                        "CREATE TABLE IF NOT EXISTS auth_users ("
                        "username TEXT PRIMARY KEY, "
                        "role TEXT NOT NULL, "
                        "display_name TEXT NOT NULL, "
                        "salt_hex TEXT NOT NULL, "
                        "password_hash TEXT NOT NULL, "
                        "is_active INTEGER NOT NULL, "
                        "created_at_ms INTEGER NOT NULL"
                        ");"
                    )
                )
                conn.execute(
                    self._adapt_ddl(
                        "CREATE TABLE IF NOT EXISTS auth_sessions ("
                        "token TEXT PRIMARY KEY, "
                        "username TEXT NOT NULL, "
                        "user_json TEXT NOT NULL, "
                        "expires_at REAL NOT NULL"
                        ");"
                    )
                )
                conn.execute(
                    self._adapt_ddl(
                        "CREATE TABLE IF NOT EXISTS auth_lockouts ("
                        "username TEXT PRIMARY KEY, "
                        "failed_count INTEGER NOT NULL, "
                        "locked_until REAL NOT NULL"
                        ");"
                    )
                )
                conn.execute(
                    self._adapt_ddl(
                        "CREATE TABLE IF NOT EXISTS auth_audit_logs ("
                        "log_id INTEGER PRIMARY KEY AUTOINCREMENT, "
                        "timestamp_epoch_ms INTEGER NOT NULL, "
                        "username TEXT NOT NULL, "
                        "event_type TEXT NOT NULL, "
                        "success INTEGER NOT NULL, "
                        "detail TEXT NOT NULL"
                        ");"
                    )
                )
                conn.execute(
                    self._adapt_ddl(
                        "CREATE INDEX IF NOT EXISTS idx_auth_audit_ts "
                        "ON auth_audit_logs (timestamp_epoch_ms DESC);"
                    )
                )
                for row in conn.execute(
                    "SELECT username, role, display_name, salt_hex, password_hash, "
                    "is_active, created_at_ms FROM auth_users;"
                ).fetchall():
                    role_val: AuthRole = "admin" if str(row[1]) == "admin" else "operator"
                    stored = _StoredUser(
                        username=str(row[0]),
                        role=role_val,
                        display_name=str(row[2]),
                        salt_hex=str(row[3]),
                        password_hash=str(row[4]),
                        is_active=bool(row[5]),
                        created_at_ms=int(row[6]),
                    )
                    self._users[stored.username] = stored
                now_sec = time.time()
                conn.execute(
                    self._adapt_sql("DELETE FROM auth_sessions WHERE expires_at <= ?;"),
                    (now_sec,),
                )
                for row in conn.execute(
                    "SELECT token, user_json, expires_at FROM auth_sessions;"
                ).fetchall():
                    user = AuthUser.model_validate_json(str(row[1]))
                    self._sessions[str(row[0])] = _SessionRecord(
                        user=user,
                        expires_at=float(row[2]),
                    )
                for row in conn.execute(
                    "SELECT username, failed_count, locked_until FROM auth_lockouts;"
                ).fetchall():
                    locked_until = float(row[2])
                    if locked_until == 0.0 or locked_until > now_sec:
                        self._lockouts[str(row[0])] = (int(row[1]), locked_until)
                audit_rows = conn.execute(
                    "SELECT timestamp_epoch_ms, username, event_type, success, detail "
                    "FROM auth_audit_logs ORDER BY log_id DESC LIMIT 500;"
                ).fetchall()
                for row in reversed(audit_rows):
                    self._audit_logs.append(
                        AuthAuditEvent(
                            timestamp_epoch_ms=int(row[0]),
                            username=str(row[1]),
                            event_type=str(row[2]),
                            success=bool(row[3]),
                            detail=str(row[4]),
                        )
                    )
                conn.commit()
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise DataIOError(
                "Failed to initialize auth persistence store",
                details={"path": str(self.db_path or "engine"), "reason": str(exc)},
            ) from exc

    def _persist_user(self, user: _StoredUser) -> None:
        if not self._has_persistence:
            return
        try:
            with self._db_connection() as conn:
                conn.execute(
                    self._adapt_sql("DELETE FROM auth_users WHERE username = ?;"),
                    (user.username,),
                )
                conn.execute(
                    self._adapt_sql(
                        "INSERT INTO auth_users "
                        "(username, role, display_name, salt_hex, password_hash, "
                        "is_active, created_at_ms) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?);"
                    ),
                    (
                        user.username,
                        user.role,
                        user.display_name,
                        user.salt_hex,
                        user.password_hash,
                        1 if user.is_active else 0,
                        user.created_at_ms,
                    ),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                "Failed to persist auth user",
                details={"username": user.username, "reason": str(exc)},
            ) from exc

    def _persist_session(self, token: str, record: _SessionRecord) -> None:
        if not self._has_persistence:
            return
        try:
            with self._db_connection() as conn:
                conn.execute(
                    self._adapt_sql("DELETE FROM auth_sessions WHERE token = ?;"),
                    (token,),
                )
                conn.execute(
                    self._adapt_sql(
                        "INSERT INTO auth_sessions "
                        "(token, username, user_json, expires_at) VALUES (?, ?, ?, ?);"
                    ),
                    (
                        token,
                        record.user.username,
                        json.dumps(record.user.model_dump(mode="json")),
                        record.expires_at,
                    ),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                "Failed to persist auth session",
                details={"reason": str(exc)},
            ) from exc

    def _delete_sessions_from_db(self, tokens: list[str]) -> None:
        if not self._has_persistence or not tokens:
            return
        try:
            with self._db_connection() as conn:
                sql = self._adapt_sql("DELETE FROM auth_sessions WHERE token = ?;")
                for tok in tokens:
                    conn.execute(sql, (tok,))
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                "Failed to prune auth sessions",
                details={"reason": str(exc)},
            ) from exc

    def _ensure_seed_user(
        self,
        *,
        username: str,
        password: str,
        role: AuthRole,
        display_name: str,
        created_at_ms: int,
    ) -> None:
        clean = username.strip()
        if not clean or clean in self._users:
            return
        salt_hex, pwd_hash = _hash_password(password)
        stored = _StoredUser(
            username=clean,
            role=role,
            display_name=display_name,
            salt_hex=salt_hex,
            password_hash=pwd_hash,
            is_active=True,
            created_at_ms=created_at_ms,
        )
        self._users[clean] = stored
        self._persist_user(stored)

    def _match_user_unlocked(self, clean: str, password: str) -> AuthUser | None:
        if not clean:
            return None
        stored = self._users.get(clean)
        if stored is None or not stored.is_active:
            return None
        if not _verify_password(
            password,
            salt_hex=stored.salt_hex,
            password_hash=stored.password_hash,
        ):
            return None
        return stored.to_auth_user()

    def _persist_lockout(self, username: str, failed_count: int, locked_until: float) -> None:
        if not self._has_persistence:
            return
        try:
            with self._db_connection() as conn:
                conn.execute(
                    self._adapt_sql("DELETE FROM auth_lockouts WHERE username = ?;"),
                    (username,),
                )
                conn.execute(
                    self._adapt_sql(
                        "INSERT INTO auth_lockouts "
                        "(username, failed_count, locked_until) VALUES (?, ?, ?);"
                    ),
                    (username, failed_count, locked_until),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                "Failed to persist auth lockout",
                details={"username": username, "reason": str(exc)},
            ) from exc

    def _delete_lockout(self, username: str) -> None:
        if not self._has_persistence:
            return
        try:
            with self._db_connection() as conn:
                conn.execute(
                    self._adapt_sql("DELETE FROM auth_lockouts WHERE username = ?;"),
                    (username,),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                "Failed to delete auth lockout",
                details={"username": username, "reason": str(exc)},
            ) from exc

    def _record_auth_event(
        self,
        username: str,
        event_type: str,
        success: bool,
        detail: str,
        *,
        now: float | None = None,
    ) -> None:
        ts_ms = int((time.time() if now is None else now) * 1000)
        event = AuthAuditEvent(
            timestamp_epoch_ms=ts_ms,
            username=username,
            event_type=event_type,
            success=success,
            detail=detail,
        )
        self._audit_logs.append(event)
        if not self._has_persistence:
            return
        try:
            with self._db_connection() as conn:
                conn.execute(
                    self._adapt_sql(
                        "INSERT INTO auth_audit_logs "
                        "(timestamp_epoch_ms, username, event_type, success, detail) "
                        "VALUES (?, ?, ?, ?, ?);"
                    ),
                    (ts_ms, username, event_type, 1 if success else 0, detail),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                "Failed to persist auth audit log",
                details={"username": username, "reason": str(exc)},
            ) from exc

    def is_locked_out(self, username: str, *, now: float | None = None) -> tuple[bool, float]:
        clean = username.strip()
        if not clean:
            return False, 0.0
        current_time = time.time() if now is None else now
        with self._lock:
            entry = self._lockouts.get(clean)
            if entry is None:
                return False, 0.0
            _, locked_until = entry
            if locked_until <= 0.0:
                return False, 0.0
            if locked_until <= current_time:
                del self._lockouts[clean]
                self._delete_lockout(clean)
                return False, 0.0
            return True, max(0.0, locked_until - current_time)

    def unlock_user(self, username: str) -> bool:
        clean = username.strip()
        with self._lock:
            if clean not in self._users and clean not in self._lockouts:
                raise InvalidInputError(
                    f"Unknown user: {clean}",
                    details={"username": clean},
                )
            had_lock = self._lockouts.pop(clean, None) is not None
            self._delete_lockout(clean)
            self._record_auth_event(
                clean,
                "user_unlocked",
                True,
                "Admin cleared login lockout" if had_lock else "Admin reset lock counters",
            )
            return had_lock

    def list_auth_audit(
        self,
        *,
        limit: int = 50,
        username: str | None = None,
    ) -> list[AuthAuditEvent]:
        clamped = max(1, min(limit, 500))
        clean_filter = username.strip() if username else ""
        with self._lock:
            items = list(reversed(self._audit_logs))
        if clean_filter:
            items = [item for item in items if item.username == clean_filter]
        return items[:clamped]

    def _evict_expired_or_oldest(self, now: float) -> list[str]:
        removed: list[str] = []
        expired_tokens = [tok for tok, record in self._sessions.items() if record.expires_at <= now]
        for tok in expired_tokens:
            del self._sessions[tok]
            removed.append(tok)
        while len(self._sessions) >= self.max_sessions:
            oldest_tok = next(iter(self._sessions))
            del self._sessions[oldest_tok]
            removed.append(oldest_tok)
        return removed

    def authenticate(
        self,
        username: str,
        password: str,
        *,
        now: float | None = None,
    ) -> tuple[str, AuthUser] | None:
        clean = username.strip()
        current_time = time.time() if now is None else now
        with self._lock:
            if clean:
                prev_count, locked_until = self._lockouts.get(clean, (0, 0.0))
                if locked_until > current_time:
                    self._record_auth_event(
                        clean,
                        "login_locked",
                        False,
                        "Account temporarily locked",
                        now=current_time,
                    )
                    return None
                if locked_until > 0.0 and locked_until <= current_time:
                    del self._lockouts[clean]
                    self._delete_lockout(clean)
                    prev_count = 0
            else:
                prev_count = 0

            user = self._match_user_unlocked(clean, password)
            if user is None:
                if clean:
                    new_count = prev_count + 1
                    if new_count >= self.max_failed_attempts:
                        locked_until_ts = current_time + self.lockout_seconds
                        self._lockouts[clean] = (new_count, locked_until_ts)
                        self._persist_lockout(clean, new_count, locked_until_ts)
                        self._record_auth_event(
                            clean,
                            "login_locked",
                            False,
                            f"Locked after {new_count} failed attempts",
                            now=current_time,
                        )
                    else:
                        self._lockouts[clean] = (new_count, 0.0)
                        self._persist_lockout(clean, new_count, 0.0)
                        self._record_auth_event(
                            clean,
                            "login_failed",
                            False,
                            f"Invalid credentials ({new_count}/{self.max_failed_attempts})",
                            now=current_time,
                        )
                return None

            if clean in self._lockouts:
                del self._lockouts[clean]
                self._delete_lockout(clean)

            token = secrets.token_urlsafe(32)
            token_hash = _hash_token(token)
            record = _SessionRecord(
                user=user,
                expires_at=current_time + self.ttl_seconds,
            )
            evicted = self._evict_expired_or_oldest(current_time)
            self._sessions[token_hash] = record
            self._delete_sessions_from_db(evicted)
            self._persist_session(token_hash, record)
            self._record_auth_event(
                user.username,
                "login_success",
                True,
                f"Role={user.role}",
                now=current_time,
            )
        return token, user

    def get_session(
        self,
        token: str | None,
        *,
        now: float | None = None,
    ) -> AuthUser | None:
        if not token or not token.strip():
            return None
        token_hash = _hash_token(token.strip())
        current_time = time.time() if now is None else now
        with self._lock:
            record = self._sessions.get(token_hash)
            if record is None:
                return None
            if record.expires_at <= current_time:
                del self._sessions[token_hash]
                self._delete_sessions_from_db([token_hash])
                return None
            stored = self._users.get(record.user.username)
            if stored is None or not stored.is_active:
                del self._sessions[token_hash]
                self._delete_sessions_from_db([token_hash])
                return None
            return stored.to_auth_user()

    def revoke(self, token: str | None) -> bool:
        if not token or not token.strip():
            return False
        token_hash = _hash_token(token.strip())
        with self._lock:
            record = self._sessions.pop(token_hash, None)
            if record is None:
                return False
            self._delete_sessions_from_db([token_hash])
            self._record_auth_event(
                record.user.username,
                "logout",
                True,
                "Session revoked",
            )
            return True

    def _revoke_user_sessions(self, username: str) -> None:
        to_remove = [tok for tok, rec in self._sessions.items() if rec.user.username == username]
        for tok in to_remove:
            del self._sessions[tok]
        self._delete_sessions_from_db(to_remove)

    def _active_admin_count(self) -> int:
        return sum(1 for u in self._users.values() if u.role == "admin" and u.is_active)

    def list_users(self) -> tuple[AuthUserRecord, ...]:
        with self._lock:
            ordered = sorted(
                self._users.values(),
                key=lambda item: (item.created_at_ms, item.username),
            )
            return tuple(item.to_record() for item in ordered)

    def create_user(
        self,
        *,
        username: str,
        password: str,
        role: AuthRole,
        display_name: str,
    ) -> AuthUserRecord:
        clean = username.strip()
        clean_name = display_name.strip() or clean
        if len(clean) < 2:
            raise InvalidInputError(
                "username must be at least 2 characters",
                details={"username": username},
            )
        if len(password) < 4:
            raise InvalidInputError("password must be at least 4 characters")
        with self._lock:
            if clean in self._users:
                raise InvalidInputError(
                    f"User already exists: {clean}",
                    details={"username": clean},
                )
            salt_hex, pwd_hash = _hash_password(password)
            stored = _StoredUser(
                username=clean,
                role=role,
                display_name=clean_name,
                salt_hex=salt_hex,
                password_hash=pwd_hash,
                is_active=True,
                created_at_ms=int(time.time() * 1000),
            )
            self._users[clean] = stored
            self._persist_user(stored)
            return stored.to_record()

    def set_user_active(self, username: str, *, is_active: bool) -> AuthUserRecord:
        clean = username.strip()
        with self._lock:
            stored = self._users.get(clean)
            if stored is None:
                raise InvalidInputError(
                    f"Unknown user: {clean}",
                    details={"username": clean},
                )
            if (
                not is_active
                and stored.role == "admin"
                and stored.is_active
                and self._active_admin_count() <= 1
            ):
                raise InvalidInputError(
                    "Cannot deactivate the last active admin account",
                    details={"username": clean},
                )
            stored.is_active = is_active
            self._persist_user(stored)
            if not is_active:
                self._revoke_user_sessions(clean)
            return stored.to_record()

    def change_password(self, username: str, *, new_password: str) -> AuthUserRecord:
        clean = username.strip()
        if len(new_password) < 4:
            raise InvalidInputError("new_password must be at least 4 characters")
        with self._lock:
            stored = self._users.get(clean)
            if stored is None:
                raise InvalidInputError(
                    f"Unknown user: {clean}",
                    details={"username": clean},
                )
            salt_hex, pwd_hash = _hash_password(new_password)
            stored.salt_hex = salt_hex
            stored.password_hash = pwd_hash
            self._persist_user(stored)
            return stored.to_record()

    def verify_and_change_password(
        self,
        username: str,
        *,
        current_password: str,
        new_password: str,
    ) -> AuthUserRecord:
        clean = username.strip()
        if len(new_password) < 4:
            raise InvalidInputError("new_password must be at least 4 characters")
        with self._lock:
            stored = self._users.get(clean)
            if stored is None:
                raise InvalidInputError(
                    f"Unknown user: {clean}",
                    details={"username": clean},
                )
            if not _verify_password(
                current_password,
                salt_hex=stored.salt_hex,
                password_hash=stored.password_hash,
            ):
                raise InvalidInputError(
                    "Current password is incorrect",
                    details={"username": clean},
                )
            salt_hex, pwd_hash = _hash_password(new_password)
            stored.salt_hex = salt_hex
            stored.password_hash = pwd_hash
            self._persist_user(stored)
            return stored.to_record()

    def delete_user(self, username: str) -> bool:
        clean = username.strip()
        with self._lock:
            stored = self._users.get(clean)
            if stored is None:
                raise InvalidInputError(
                    f"Unknown user: {clean}",
                    details={"username": clean},
                )
            if stored.role == "admin" and stored.is_active and self._active_admin_count() <= 1:
                raise InvalidInputError(
                    "Cannot delete the last active admin account",
                    details={"username": clean},
                )
            del self._users[clean]
            self._revoke_user_sessions(clean)
            if self._has_persistence:
                try:
                    with self._db_connection() as conn:
                        conn.execute(
                            self._adapt_sql("DELETE FROM auth_users WHERE username = ?;"),
                            (clean,),
                        )
                        conn.commit()
                except sqlite3.Error as exc:
                    raise DataIOError(
                        "Failed to delete auth user",
                        details={"username": clean, "reason": str(exc)},
                    ) from exc
            return True


def extract_session_token(headers: Mapping[str, str]) -> str | None:
    lowered = {str(k).lower(): str(v) for k, v in headers.items()}
    auth_header = lowered.get("authorization", "").strip()
    if auth_header:
        parts = auth_header.split(None, 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()
    session_header = lowered.get("x-session-token", "").strip()
    if session_header:
        return session_header
    return None


def is_admin_only_path(path: str, method: str) -> bool:
    clean_path = path.rstrip("/") or "/"
    upper_method = method.upper()
    if clean_path == "/v1/watchlist/check" and upper_method == "POST":
        return False
    if clean_path == "/v1/parking/tariff" and upper_method == "POST":
        return True
    if clean_path == "/v1/parking/subscriptions" and upper_method in ("POST", "DELETE"):
        return True
    if clean_path == "/v1/parking/zones" and upper_method == "POST":
        return True
    if clean_path == "/v1/parking/visitors" and upper_method == "DELETE":
        return True
    if clean_path == "/v1/gate/hardware/config" and upper_method == "POST":
        return True
    if (clean_path == "/v1/sites" or clean_path.startswith("/v1/sites/")) and upper_method in (
        "POST",
        "DELETE",
    ):
        return True
    if clean_path in ("/v1/parking/analytics", "/v1/parking/report.csv"):
        return True
    admin_prefixes = (
        "/v1/admin",
        "/v1/alerts",
        "/v1/auth/audit",
        "/v1/auth/users",
        "/v1/info",
        "/v1/audit",
        "/v1/active-learning",
        "/v1/cache",
        "/v1/metrics/summary",
        "/v1/shadow",
        "/v1/webhooks",
        "/v1/drift",
        "/v1/monitoring/drift",
        "/v1/plugins",
        "/v1/reports",
        "/v1/enforcement",
        "/v1/toll",
        "/v1/watchlist",
    )
    return any(
        clean_path == prefix or clean_path.startswith(f"{prefix}/") for prefix in admin_prefixes
    )


__all__ = [
    "ADMIN_PERMISSIONS",
    "OPERATOR_PERMISSIONS",
    "AuthAuditEvent",
    "AuthRole",
    "AuthUser",
    "AuthUserRecord",
    "SessionManager",
    "extract_session_token",
    "is_admin_only_path",
]
