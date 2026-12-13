import secrets
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict

AuthRole = Literal["admin", "operator"]

ADMIN_PERMISSIONS: tuple[str, ...] = (
    "dashboard",
    "scan",
    "video",
    "camera",
    "parking",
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
)


class AuthUser(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    username: str
    role: AuthRole
    display_name: str
    permissions: tuple[str, ...]


@dataclass(frozen=True)
class _SessionRecord:
    user: AuthUser
    expires_at: float


class SessionManager:
    """In-memory session store with constant-time credential verification and TTL eviction."""

    def __init__(
        self,
        *,
        admin_username: str,
        admin_password: str,
        operator_username: str,
        operator_password: str,
        ttl_seconds: float = 43200.0,
        max_sessions: int = 1024,
    ) -> None:
        if ttl_seconds <= 0.0:
            msg = "ttl_seconds must be > 0.0"
            raise ValueError(msg)
        if max_sessions < 1:
            msg = "max_sessions must be >= 1"
            raise ValueError(msg)
        self._admin_username = admin_username
        self._admin_password = admin_password
        self._operator_username = operator_username
        self._operator_password = operator_password
        self.ttl_seconds = ttl_seconds
        self.max_sessions = max_sessions
        self._sessions: dict[str, _SessionRecord] = {}
        self._lock = threading.Lock()

    def _match_user(self, username: str, password: str) -> AuthUser | None:
        candidate_user = username.strip()
        is_admin = secrets.compare_digest(candidate_user, self._admin_username) & (
            secrets.compare_digest(password, self._admin_password)
        )
        if is_admin:
            return AuthUser(
                username=self._admin_username,
                role="admin",
                display_name="Sistem Yöneticisi",
                permissions=ADMIN_PERMISSIONS,
            )
        is_operator = secrets.compare_digest(candidate_user, self._operator_username) & (
            secrets.compare_digest(password, self._operator_password)
        )
        if is_operator:
            return AuthUser(
                username=self._operator_username,
                role="operator",
                display_name="Saha Operatörü",
                permissions=OPERATOR_PERMISSIONS,
            )
        return None

    def _evict_expired_or_oldest(self, now: float) -> None:
        expired_tokens = [tok for tok, record in self._sessions.items() if record.expires_at <= now]
        for tok in expired_tokens:
            del self._sessions[tok]
        while len(self._sessions) >= self.max_sessions:
            oldest_tok = next(iter(self._sessions))
            del self._sessions[oldest_tok]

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
        current_time = time.monotonic() if now is None else now
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._evict_expired_or_oldest(current_time)
            self._sessions[token] = _SessionRecord(
                user=user,
                expires_at=current_time + self.ttl_seconds,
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
        current_time = time.monotonic() if now is None else now
        with self._lock:
            record = self._sessions.get(token)
            if record is None:
                return None
            if record.expires_at <= current_time:
                del self._sessions[token]
                return None
            return record.user

    def revoke(self, token: str | None) -> bool:
        if not token or not token.strip():
            return False
        with self._lock:
            return self._sessions.pop(token, None) is not None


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
    admin_prefixes = (
        "/v1/info",
        "/v1/audit",
        "/v1/active-learning",
        "/v1/cache",
        "/v1/metrics/summary",
        "/v1/shadow",
        "/v1/webhooks",
        "/v1/drift",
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
    "SessionManager",
    "extract_session_token",
    "is_admin_only_path",
]
