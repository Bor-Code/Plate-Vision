from __future__ import annotations

import threading
import time
from collections import deque
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine


class KeepAliveHeartbeat(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source: str
    path: str
    status_code: int
    timestamp_epoch_ms: int = Field(ge=0)


class UptimeStatusSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    started_epoch_ms: int = Field(ge=0)
    uptime_seconds: float = Field(ge=0.0)
    uptime_human: str
    total_pings: int = Field(ge=0)
    last_ping_epoch_ms: int | None = None
    seconds_since_last_ping: float | None = None
    keepalive_healthy: bool
    db_dialect: str
    db_latency_ms: float = Field(ge=0.0)
    db_ok: bool
    recent_heartbeats: tuple[KeepAliveHeartbeat, ...]


def format_uptime_human(seconds: float) -> str:
    total = max(0, int(seconds))
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h {minutes}m {secs:02d}s"
    if hours > 0:
        return f"{hours}h {minutes}m {secs:02d}s"
    return f"{minutes}m {secs:02d}s"


class UptimeMonitor:
    """Thread-safe service uptime, keep-alive heartbeat, and DB latency monitor."""

    def __init__(self, *, max_heartbeats: int = 50) -> None:
        self.started_epoch_ms = int(time.time() * 1000)
        self.started_monotonic = time.monotonic()
        self._lock = threading.Lock()
        self._total_pings = 0
        self._last_ping_epoch_ms: int | None = None
        self._last_ping_monotonic: float | None = None
        self._heartbeats: deque[KeepAliveHeartbeat] = deque(maxlen=max(1, max_heartbeats))

    def record_ping(
        self,
        path: str,
        *,
        source: str = "http",
        status_code: int = 200,
    ) -> KeepAliveHeartbeat:
        clean_source = source.strip()[:64] or "http"
        clean_path = path.strip()[:128] or "/ping"
        now_ms = int(time.time() * 1000)
        now_mono = time.monotonic()
        hb = KeepAliveHeartbeat(
            source=clean_source,
            path=clean_path,
            status_code=status_code,
            timestamp_epoch_ms=now_ms,
        )
        with self._lock:
            self._total_pings += 1
            self._last_ping_epoch_ms = now_ms
            self._last_ping_monotonic = now_mono
            self._heartbeats.append(hb)
        return hb

    def snapshot(
        self,
        db_engine: DatabaseEngine,
        *,
        stale_threshold_seconds: float = 900.0,
    ) -> UptimeStatusSnapshot:
        uptime_sec = max(0.0, time.monotonic() - self.started_monotonic)
        db_start = time.perf_counter()
        db_dialect = db_engine.parsed.dialect
        db_ok = False
        try:
            health = db_engine.health_check()
            db_dialect = health.dialect
            db_ok = bool(health.integrity_ok)
        except Exception:
            db_ok = False
        db_latency_ms = round(max(0.0, (time.perf_counter() - db_start) * 1000.0), 3)

        with self._lock:
            total_pings = self._total_pings
            last_ping_ms = self._last_ping_epoch_ms
            last_ping_mono = self._last_ping_monotonic
            recent = tuple(reversed(self._heartbeats))

        if last_ping_mono is not None:
            elapsed_since = round(max(0.0, time.monotonic() - last_ping_mono), 3)
            since_last: float | None = elapsed_since
            keepalive_healthy = elapsed_since <= stale_threshold_seconds
        else:
            since_last = None
            keepalive_healthy = uptime_sec <= stale_threshold_seconds

        return UptimeStatusSnapshot(
            started_epoch_ms=self.started_epoch_ms,
            uptime_seconds=round(uptime_sec, 3),
            uptime_human=format_uptime_human(uptime_sec),
            total_pings=total_pings,
            last_ping_epoch_ms=last_ping_ms,
            seconds_since_last_ping=since_last,
            keepalive_healthy=keepalive_healthy,
            db_dialect=db_dialect,
            db_latency_ms=db_latency_ms,
            db_ok=db_ok,
            recent_heartbeats=recent,
        )


__all__ = [
    "KeepAliveHeartbeat",
    "UptimeMonitor",
    "UptimeStatusSnapshot",
    "format_uptime_human",
]
