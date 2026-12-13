import secrets
import threading
import time
from collections import deque
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError


class RateLimitDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    allowed: bool
    remaining: int = Field(ge=0)
    reset_after_seconds: float = Field(ge=0.0)


class SlidingWindowRateLimiter:
    def __init__(
        self,
        max_requests_per_window: int = 600,
        window_seconds: float = 60.0,
        *,
        max_clients: int = 10_000,
    ) -> None:
        if max_requests_per_window < 1:
            msg = "max_requests_per_window must be >= 1"
            raise ValueError(msg)
        if window_seconds <= 0.0:
            msg = "window_seconds must be > 0.0"
            raise ValueError(msg)
        if max_clients < 1:
            msg = "max_clients must be >= 1"
            raise ValueError(msg)
        self.max_requests_per_window = max_requests_per_window
        self.window_seconds = window_seconds
        self.max_clients = max_clients
        self._history: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _evict_if_full(self, cutoff: float) -> None:
        if len(self._history) < self.max_clients:
            return
        stale_keys = [
            key for key, entries in self._history.items() if not entries or entries[-1] <= cutoff
        ]
        for key in stale_keys:
            del self._history[key]
        while len(self._history) >= self.max_clients:
            oldest_key = next(iter(self._history))
            del self._history[oldest_key]

    def check(
        self,
        client_key: str,
        now: float | None = None,
    ) -> RateLimitDecision:
        current_time = time.monotonic() if now is None else now
        cutoff = current_time - self.window_seconds
        with self._lock:
            bucket = self._history.get(client_key)
            if bucket is None:
                self._evict_if_full(cutoff)
                bucket = deque()
                self._history[client_key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests_per_window:
                oldest = bucket[0]
                reset_after = max(0.0, self.window_seconds - (current_time - oldest))
                return RateLimitDecision(
                    allowed=False,
                    remaining=0,
                    reset_after_seconds=round(reset_after, 4),
                )

            bucket.append(current_time)
            oldest = bucket[0]
            reset_after = max(0.0, self.window_seconds - (current_time - oldest))
            remaining = max(0, self.max_requests_per_window - len(bucket))
            return RateLimitDecision(
                allowed=True,
                remaining=remaining,
                reset_after_seconds=round(reset_after, 4),
            )


def resolve_safe_export_path(requested_path: str | Path, base_dir: Path) -> Path:
    raw_str = str(requested_path).strip()
    if not raw_str or "\x00" in raw_str:
        raise InvalidInputError(
            "Export path must be a non-empty path without null bytes",
            details={"output_path": raw_str},
        )
    raw_path = Path(raw_str)
    if ".." in raw_path.parts:
        raise InvalidInputError(
            "Path traversal segments ('..') are not allowed in export path",
            details={"output_path": raw_str},
        )
    resolved_base = base_dir.resolve()
    candidate = (
        raw_path.resolve() if raw_path.is_absolute() else (resolved_base / raw_path).resolve()
    )
    if not candidate.is_relative_to(resolved_base) or candidate == resolved_base:
        raise InvalidInputError(
            "Export path must stay within configured export directory",
            details={"output_path": raw_str, "allowed_dir": str(resolved_base)},
        )
    return candidate


def verify_api_key(
    provided_key: str | None,
    configured_keys: tuple[str, ...],
) -> bool:
    if not configured_keys:
        return True
    if not provided_key:
        return False
    return any(secrets.compare_digest(provided_key, valid_key) for valid_key in configured_keys)


def verify_client_ip(
    client_host: str,
    allowed_ips: tuple[str, ...],
) -> bool:
    cleaned = tuple(item.strip() for item in allowed_ips if item.strip())
    if not cleaned or "*" in cleaned:
        return True
    candidate = client_host.strip()
    return bool(candidate) and candidate in cleaned


def resolve_cors_origin(
    request_origin: str | None,
    allowed_origins: tuple[str, ...],
) -> str | None:
    cleaned = tuple(item.strip() for item in allowed_origins if item.strip())
    if not cleaned or request_origin is None:
        return None
    origin = request_origin.strip()
    if not origin:
        return None
    if "*" in cleaned:
        return "*"
    if origin in cleaned:
        return origin
    return None


__all__ = [
    "RateLimitDecision",
    "SlidingWindowRateLimiter",
    "resolve_cors_origin",
    "resolve_safe_export_path",
    "verify_api_key",
    "verify_client_ip",
]
