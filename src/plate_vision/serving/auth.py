import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from plate_vision.utils.exceptions import DataIOError, InvalidInputError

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
    ) -> None:
        if ttl_seconds <= 0.0:
            msg = "ttl_seconds must be > 0.0"
            raise ValueError(msg)
        if max_sessions < 1:
            msg = "max_sessions must be >= 1"
            raise ValueError(msg)
        self.ttl_seconds = ttl_seconds
        self.max_sessions = max_sessions
        self.db_path = db_path
        self._users: dict[str, _StoredUser] = {}
        self._sessions: dict[str, _SessionRecord] = {}
        self._lock = threading.Lock()

        now_ms = int(time.time() * 1000)
        if self.db_path is not None:
            self._init_and_load_db(self.db_path)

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

    def _init_and_load_db(self, db_path: Path) -> None:
        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(db_path)) as conn:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute(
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
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS auth_sessions ("
                    "token TEXT PRIMARY KEY, "
                    "username TEXT NOT NULL, "
                    "user_json TEXT NOT NULL, "
                    "expires_at REAL NOT NULL"
                    ");"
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
                conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?;", (now_sec,))
                for row in conn.execute(
                    "SELECT token, user_json, expires_at FROM auth_sessions;"
                ).fetchall():
                    user = AuthUser.model_validate_json(str(row[1]))
                    self._sessions[str(row[0])] = _SessionRecord(
                        user=user,
                        expires_at=float(row[2]),
                    )
                conn.commit()
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise DataIOError(
                f"Failed to initialize auth SQLite store at {db_path}",
                details={"path": str(db_path), "reason": str(exc)},
            ) from exc

    def _persist_user(self, user: _StoredUser) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO auth_users "
                    "(username, role, display_name, salt_hex, password_hash, "
                    "is_active, created_at_ms) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?);",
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
                f"Failed to persist auth user to {self.db_path}",
                details={"username": user.username, "reason": str(exc)},
            ) from exc

    def _persist_session(self, token: str, record: _SessionRecord) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO auth_sessions "
                    "(token, username, user_json, expires_at) VALUES (?, ?, ?, ?);",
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
                f"Failed to persist auth session to {self.db_path}",
                details={"reason": str(exc)},
            ) from exc

    def _delete_sessions_from_db(self, tokens: list[str]) -> None:
        if self.db_path is None or not tokens:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.executemany(
                    "DELETE FROM auth_sessions WHERE token = ?;",
                    [(tok,) for tok in tokens],
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to prune auth sessions in {self.db_path}",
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

    def _match_user(self, username: str, password: str) -> AuthUser | None:
        clean = username.strip()
        if not clean:
            return None
        with self._lock:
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
        user = self._match_user(username, password)
        if user is None:
            return None
        current_time = time.time() if now is None else now
        token = secrets.token_urlsafe(32)
        record = _SessionRecord(
            user=user,
            expires_at=current_time + self.ttl_seconds,
        )
        with self._lock:
            evicted = self._evict_expired_or_oldest(current_time)
            self._sessions[token] = record
            self._delete_sessions_from_db(evicted)
            self._persist_session(token, record)
        return token, user

    def get_session(
        self,
        token: str | None,
        *,
        now: float | None = None,
    ) -> AuthUser | None:
        if not token or not token.strip():
            return None
        current_time = time.time() if now is None else now
        with self._lock:
            record = self._sessions.get(token)
            if record is None:
                return None
            if record.expires_at <= current_time:
                del self._sessions[token]
                self._delete_sessions_from_db([token])
                return None
            stored = self._users.get(record.user.username)
            if stored is None or not stored.is_active:
                del self._sessions[token]
                self._delete_sessions_from_db([token])
                return None
            return stored.to_auth_user()

    def revoke(self, token: str | None) -> bool:
        if not token or not token.strip():
            return False
        with self._lock:
            existed = self._sessions.pop(token, None) is not None
            if existed:
                self._delete_sessions_from_db([token])
            return existed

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
            if self.db_path is not None:
                try:
                    with closing(sqlite3.connect(self.db_path)) as conn:
                        conn.execute("DELETE FROM auth_users WHERE username = ?;", (clean,))
                        conn.commit()
                except sqlite3.Error as exc:
                    raise DataIOError(
                        f"Failed to delete auth user from {self.db_path}",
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
    if clean_path in ("/v1/parking/analytics", "/v1/parking/report.csv"):
        return True
    admin_prefixes = (
        "/v1/admin",
        "/v1/alerts",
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
    "AuthRole",
    "AuthUser",
    "AuthUserRecord",
    "SessionManager",
    "extract_session_token",
    "is_admin_only_path",
]
