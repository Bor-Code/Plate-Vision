import threading
import time
from collections import deque
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EventSeverity = Literal["info", "ok", "warn", "alert"]


class RealtimeEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: int = Field(ge=1)
    event_type: str = Field(min_length=1)
    timestamp_epoch_ms: int = Field(ge=0)
    plate_text: str = ""
    country_code: str = "TR"
    summary: str = Field(min_length=1)
    severity: EventSeverity = "info"


class RealtimeEventHub:
    """Thread-safe ring-buffered event hub supporting SSE fan-out."""

    def __init__(self, *, max_history: int = 200) -> None:
        self._events: deque[RealtimeEvent] = deque(maxlen=max(1, max_history))
        self._cond = threading.Condition()
        self._next_id = 1

    @property
    def last_event_id(self) -> int:
        with self._cond:
            return self._next_id - 1

    def publish(
        self,
        *,
        event_type: str,
        summary: str,
        plate_text: str = "",
        country_code: str = "TR",
        severity: EventSeverity = "info",
    ) -> RealtimeEvent:
        with self._cond:
            event = RealtimeEvent(
                event_id=self._next_id,
                event_type=event_type.strip() or "info",
                timestamp_epoch_ms=int(time.time() * 1000),
                plate_text=plate_text.strip(),
                country_code=(country_code.strip().upper() or "TR"),
                summary=summary.strip() or event_type,
                severity=severity,
            )
            self._next_id += 1
            self._events.append(event)
            self._cond.notify_all()
            return event

    def recent(self, *, after_id: int = 0, limit: int = 30) -> tuple[RealtimeEvent, ...]:
        capped = max(1, limit)
        with self._cond:
            filtered = [ev for ev in self._events if ev.event_id > after_id]
            return tuple(filtered[-capped:])

    def wait_for_events(
        self,
        *,
        after_id: int,
        timeout_seconds: float = 15.0,
    ) -> tuple[RealtimeEvent, ...]:
        deadline = time.monotonic() + max(0.05, timeout_seconds)
        with self._cond:
            matched = [ev for ev in self._events if ev.event_id > after_id]
            while not matched:
                remaining = deadline - time.monotonic()
                if remaining <= 0.0:
                    return ()
                self._cond.wait(timeout=remaining)
                matched = [ev for ev in self._events if ev.event_id > after_id]
            return tuple(matched)

    @staticmethod
    def format_sse(event: RealtimeEvent) -> str:
        return (
            f"id: {event.event_id}\nevent: {event.event_type}\ndata: {event.model_dump_json()}\n\n"
        )


__all__ = [
    "EventSeverity",
    "RealtimeEvent",
    "RealtimeEventHub",
]
