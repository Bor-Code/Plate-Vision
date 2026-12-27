from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

BaySlotRole = Literal["office_day", "resident_night", "visitor_flex"]


class BayScheduleAllocation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    allocation_id: str
    slot_id: str
    plate_text: str
    role: BaySlotRole
    day_of_week: str
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=1, le=24)
    created_epoch_ms: int = Field(ge=0)


class BaySharingSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_allocations: int = Field(ge=0)
    unique_slots: int = Field(ge=0)
    allocations: tuple[BayScheduleAllocation, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_role(raw: str) -> BaySlotRole:
    val = raw.strip().lower()
    if val == "resident_night":
        return "resident_night"
    if val == "visitor_flex":
        return "visitor_flex"
    return "office_day"


class SharedBayScheduler:
    """Dual-dialect time-slot shared parking bay scheduler with overlap detection."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS bay_schedule_allocations ("
                    "allocation_id TEXT PRIMARY KEY, "
                    "slot_id TEXT NOT NULL, "
                    "plate_text TEXT NOT NULL, "
                    "role TEXT NOT NULL, "
                    "day_of_week TEXT NOT NULL, "
                    "start_hour INTEGER NOT NULL, "
                    "end_hour INTEGER NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.commit()

    def create_allocation(
        self,
        *,
        slot_id: str,
        plate_text: str,
        role: BaySlotRole,
        start_hour: int,
        end_hour: int,
        day_of_week: str = "daily",
    ) -> BayScheduleAllocation:
        clean_slot = slot_id.strip().upper()
        clean_plate = _normalize_plate(plate_text)
        clean_day = day_of_week.strip().lower() or "daily"
        if not clean_slot or len(clean_plate) < 2:
            raise InvalidInputError("slot_id and plate_text are required")
        if start_hour < 0 or end_hour > 24 or start_hour >= end_hour:
            raise InvalidInputError("Hours must satisfy 0 <= start_hour < end_hour <= 24")
        allocation_id = f"bay-{uuid.uuid4().hex[:10]}"
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            existing = conn.execute(
                self.engine.adapt_sql(
                    "SELECT allocation_id, start_hour, end_hour FROM bay_schedule_allocations "
                    "WHERE slot_id = ? AND day_of_week = ?;"
                ),
                (clean_slot, clean_day),
            ).fetchall()
            for row in existing:
                ex_start = int(str(row[1]))
                ex_end = int(str(row[2]))
                if start_hour < ex_end and ex_start < end_hour:
                    raise InvalidInputError(
                        f"Time overlap on slot {clean_slot} ({ex_start}:00-{ex_end}:00)"
                    )
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO bay_schedule_allocations "
                    "(allocation_id, slot_id, plate_text, role, day_of_week, "
                    "start_hour, end_hour, created_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?);"
                ),
                (
                    allocation_id,
                    clean_slot,
                    clean_plate,
                    role,
                    clean_day,
                    start_hour,
                    end_hour,
                    now_ms,
                ),
            )
            conn.commit()
        return BayScheduleAllocation(
            allocation_id=allocation_id,
            slot_id=clean_slot,
            plate_text=clean_plate,
            role=role,
            day_of_week=clean_day,
            start_hour=start_hour,
            end_hour=end_hour,
            created_epoch_ms=now_ms,
        )

    def delete_allocation(self, allocation_id: str) -> bool:
        clean_id = allocation_id.strip()
        with self._lock, self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT allocation_id FROM bay_schedule_allocations WHERE allocation_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
            if row is None:
                raise InvalidInputError(f"Unknown allocation: {clean_id}")
            conn.execute(
                self.engine.adapt_sql(
                    "DELETE FROM bay_schedule_allocations WHERE allocation_id = ?;"
                ),
                (clean_id,),
            )
            conn.commit()
        return True

    def summary(self, *, slot_id: str | None = None, limit: int = 60) -> BaySharingSummary:
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            rows = conn.execute(
                "SELECT allocation_id, slot_id, plate_text, role, day_of_week, "
                "start_hour, end_hour, created_epoch_ms FROM bay_schedule_allocations "
                "ORDER BY slot_id ASC, start_hour ASC;"
            ).fetchall()
        all_items = tuple(
            BayScheduleAllocation(
                allocation_id=str(r[0]),
                slot_id=str(r[1]),
                plate_text=str(r[2]),
                role=_as_role(str(r[3])),
                day_of_week=str(r[4]),
                start_hour=int(str(r[5])),
                end_hour=int(str(r[6])),
                created_epoch_ms=max(0, int(str(r[7]))),
            )
            for r in rows
        )
        slot_filter = (slot_id or "").strip().upper()
        filtered = tuple(a for a in all_items if not slot_filter or a.slot_id == slot_filter)[
            :clamped
        ]
        return BaySharingSummary(
            total_allocations=len(all_items),
            unique_slots=len({a.slot_id for a in all_items}),
            allocations=filtered,
        )


__all__ = [
    "BayScheduleAllocation",
    "BaySharingSummary",
    "BaySlotRole",
    "SharedBayScheduler",
]
