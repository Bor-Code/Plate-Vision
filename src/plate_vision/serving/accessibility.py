from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

AssistanceNeed = Literal[
    "wheelchair",
    "escort",
    "priority_bay",
    "visual_guidance",
    "medical_priority",
]
AssistanceStatus = Literal["requested", "dispatched", "completed", "cancelled"]


class AssistanceRequestRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    request_id: str
    plate_text: str
    need_type: AssistanceNeed
    location: str
    attendant: str
    assigned_bay: str
    status: AssistanceStatus
    notes: str
    created_epoch_ms: int = Field(ge=0)
    completed_epoch_ms: int | None = None


class AccessibilitySummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    requested_count: int = Field(ge=0)
    dispatched_count: int = Field(ge=0)
    completed_count: int = Field(ge=0)
    avg_response_minutes: float = Field(ge=0.0)
    requests: tuple[AssistanceRequestRecord, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_need(raw: str) -> AssistanceNeed:
    val = raw.strip().lower()
    if val == "escort":
        return "escort"
    if val == "priority_bay":
        return "priority_bay"
    if val == "visual_guidance":
        return "visual_guidance"
    if val == "medical_priority":
        return "medical_priority"
    return "wheelchair"


def _as_status(raw: str) -> AssistanceStatus:
    val = raw.strip().lower()
    if val == "dispatched":
        return "dispatched"
    if val == "completed":
        return "completed"
    if val == "cancelled":
        return "cancelled"
    return "requested"


class AccessibilityAssistanceManager:
    """Dual-dialect accessibility and priority parking assistance desk."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS accessibility_requests ("
                    "request_id TEXT PRIMARY KEY, "
                    "plate_text TEXT NOT NULL, "
                    "need_type TEXT NOT NULL, "
                    "location TEXT NOT NULL, "
                    "attendant TEXT NOT NULL, "
                    "assigned_bay TEXT NOT NULL, "
                    "status TEXT NOT NULL, "
                    "notes TEXT NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL, "
                    "completed_epoch_ms INTEGER"
                    ");"
                )
            )
            conn.commit()

    @staticmethod
    def _row_to_record(row: tuple[object, ...]) -> AssistanceRequestRecord:
        comp_raw = row[9]
        return AssistanceRequestRecord(
            request_id=str(row[0]),
            plate_text=str(row[1]),
            need_type=_as_need(str(row[2])),
            location=str(row[3]),
            attendant=str(row[4]),
            assigned_bay=str(row[5]),
            status=_as_status(str(row[6])),
            notes=str(row[7]),
            created_epoch_ms=max(0, int(str(row[8]))),
            completed_epoch_ms=int(str(comp_raw)) if comp_raw is not None else None,
        )

    def create_request(
        self,
        *,
        plate_text: str,
        need_type: AssistanceNeed,
        location: str,
        notes: str = "",
        created_epoch_ms: int | None = None,
    ) -> AssistanceRequestRecord:
        clean_plate = _normalize_plate(plate_text)
        clean_loc = location.strip()[:80]
        if len(clean_plate) < 2 or not clean_loc:
            raise InvalidInputError("plate_text and location are required")
        clean_notes = notes.strip()[:240]
        now_ms = int(time.time() * 1000) if created_epoch_ms is None else created_epoch_ms
        request_id = f"acc-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO accessibility_requests "
                    "(request_id, plate_text, need_type, location, attendant, assigned_bay, "
                    "status, notes, created_epoch_ms, completed_epoch_ms) "
                    "VALUES (?, ?, ?, ?, '', '', 'requested', ?, ?, NULL);"
                ),
                (request_id, clean_plate, need_type, clean_loc, clean_notes, now_ms),
            )
            conn.commit()
        return AssistanceRequestRecord(
            request_id=request_id,
            plate_text=clean_plate,
            need_type=need_type,
            location=clean_loc,
            attendant="",
            assigned_bay="",
            status="requested",
            notes=clean_notes,
            created_epoch_ms=now_ms,
            completed_epoch_ms=None,
        )

    def update_request(
        self,
        request_id: str,
        *,
        status: AssistanceStatus,
        attendant: str = "",
        assigned_bay: str = "",
        now_epoch_ms: int | None = None,
    ) -> AssistanceRequestRecord:
        clean_id = request_id.strip()
        now_ms = int(time.time() * 1000) if now_epoch_ms is None else now_epoch_ms
        with self._lock, self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT request_id, plate_text, need_type, location, attendant, assigned_bay, "
                    "status, notes, created_epoch_ms, completed_epoch_ms "
                    "FROM accessibility_requests WHERE request_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
            if row is None:
                raise InvalidInputError(f"Unknown assistance request: {clean_id}")
            current = self._row_to_record(tuple(row))
            new_att = attendant.strip()[:60] or current.attendant
            new_bay = assigned_bay.strip().upper()[:24] or current.assigned_bay
            comp_ms = now_ms if status == "completed" else current.completed_epoch_ms
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE accessibility_requests "
                    "SET status = ?, attendant = ?, assigned_bay = ?, completed_epoch_ms = ? "
                    "WHERE request_id = ?;"
                ),
                (status, new_att, new_bay, comp_ms, clean_id),
            )
            conn.commit()
            updated = conn.execute(
                self.engine.adapt_sql(
                    "SELECT request_id, plate_text, need_type, location, attendant, assigned_bay, "
                    "status, notes, created_epoch_ms, completed_epoch_ms "
                    "FROM accessibility_requests WHERE request_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
        assert updated is not None
        return self._row_to_record(tuple(updated))

    def summary(self, *, status: str | None = None, limit: int = 50) -> AccessibilitySummary:
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            rows = conn.execute(
                "SELECT request_id, plate_text, need_type, location, attendant, assigned_bay, "
                "status, notes, created_epoch_ms, completed_epoch_ms "
                "FROM accessibility_requests ORDER BY created_epoch_ms DESC;"
            ).fetchall()
        all_reqs = tuple(self._row_to_record(tuple(r)) for r in rows)
        status_filter = (status or "").strip().lower()
        filtered = tuple(r for r in all_reqs if not status_filter or r.status == status_filter)[
            :clamped
        ]
        durations = [
            max(0.0, (r.completed_epoch_ms - r.created_epoch_ms) / 60_000.0)
            for r in all_reqs
            if r.status == "completed" and r.completed_epoch_ms is not None
        ]
        avg_min = round(sum(durations) / len(durations), 2) if durations else 0.0
        return AccessibilitySummary(
            requested_count=sum(1 for r in all_reqs if r.status == "requested"),
            dispatched_count=sum(1 for r in all_reqs if r.status == "dispatched"),
            completed_count=sum(1 for r in all_reqs if r.status == "completed"),
            avg_response_minutes=avg_min,
            requests=filtered,
        )


__all__ = [
    "AccessibilityAssistanceManager",
    "AccessibilitySummary",
    "AssistanceNeed",
    "AssistanceRequestRecord",
    "AssistanceStatus",
]
