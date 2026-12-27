from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

AbandonedStage = Literal["flagged", "notice_placed", "police_notified", "towed", "owner_claimed"]


class AbandonedVehicleCase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str
    plate_text: str
    location_slot: str
    days_parked: int = Field(ge=1)
    stage: AbandonedStage
    notes: str
    created_epoch_ms: int = Field(ge=0)
    updated_epoch_ms: int = Field(ge=0)


class AbandonedSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    flagged_count: int = Field(ge=0)
    notice_count: int = Field(ge=0)
    police_count: int = Field(ge=0)
    towed_count: int = Field(ge=0)
    cases: tuple[AbandonedVehicleCase, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_stage(raw: str) -> AbandonedStage:
    val = raw.strip().lower()
    if val == "notice_placed":
        return "notice_placed"
    if val == "police_notified":
        return "police_notified"
    if val == "towed":
        return "towed"
    if val == "owner_claimed":
        return "owner_claimed"
    return "flagged"


class AbandonedVehicleTracker:
    """Dual-dialect abandoned / long-term stationary vehicle tracker."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS abandoned_vehicle_cases ("
                    "case_id TEXT PRIMARY KEY, "
                    "plate_text TEXT NOT NULL, "
                    "location_slot TEXT NOT NULL, "
                    "days_parked INTEGER NOT NULL, "
                    "stage TEXT NOT NULL, "
                    "notes TEXT NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL, "
                    "updated_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.commit()

    def flag_vehicle(
        self,
        *,
        plate_text: str,
        location_slot: str,
        days_parked: int,
        notes: str = "",
    ) -> AbandonedVehicleCase:
        clean_plate = _normalize_plate(plate_text)
        clean_slot = location_slot.strip().upper()[:32]
        if len(clean_plate) < 2 or not clean_slot:
            raise InvalidInputError("plate_text and location_slot are required")
        safe_days = max(1, int(days_parked))
        clean_notes = notes.strip()[:240]
        now_ms = int(time.time() * 1000)
        case_id = f"abd-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO abandoned_vehicle_cases "
                    "(case_id, plate_text, location_slot, days_parked, stage, notes, "
                    "created_epoch_ms, updated_epoch_ms) "
                    "VALUES (?, ?, ?, ?, 'flagged', ?, ?, ?);"
                ),
                (case_id, clean_plate, clean_slot, safe_days, clean_notes, now_ms, now_ms),
            )
            conn.commit()
        return AbandonedVehicleCase(
            case_id=case_id,
            plate_text=clean_plate,
            location_slot=clean_slot,
            days_parked=safe_days,
            stage="flagged",
            notes=clean_notes,
            created_epoch_ms=now_ms,
            updated_epoch_ms=now_ms,
        )

    def advance_case(
        self,
        case_id: str,
        *,
        stage: AbandonedStage,
        notes: str = "",
    ) -> AbandonedVehicleCase:
        clean_id = case_id.strip()
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT case_id, plate_text, location_slot, days_parked, stage, notes, "
                    "created_epoch_ms, updated_epoch_ms "
                    "FROM abandoned_vehicle_cases WHERE case_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
            if row is None:
                raise InvalidInputError(f"Unknown abandoned vehicle case: {clean_id}")
            merged_notes = notes.strip()[:240] if notes.strip() else str(row[5])
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE abandoned_vehicle_cases SET stage = ?, notes = ?, "
                    "updated_epoch_ms = ? WHERE case_id = ?;"
                ),
                (stage, merged_notes, now_ms, clean_id),
            )
            conn.commit()
            updated = conn.execute(
                self.engine.adapt_sql(
                    "SELECT case_id, plate_text, location_slot, days_parked, stage, notes, "
                    "created_epoch_ms, updated_epoch_ms "
                    "FROM abandoned_vehicle_cases WHERE case_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
        assert updated is not None
        return AbandonedVehicleCase(
            case_id=str(updated[0]),
            plate_text=str(updated[1]),
            location_slot=str(updated[2]),
            days_parked=max(1, int(str(updated[3]))),
            stage=_as_stage(str(updated[4])),
            notes=str(updated[5]),
            created_epoch_ms=max(0, int(str(updated[6]))),
            updated_epoch_ms=max(0, int(str(updated[7]))),
        )

    def summary(self, *, stage: str | None = None, limit: int = 50) -> AbandonedSummary:
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            rows = conn.execute(
                "SELECT case_id, plate_text, location_slot, days_parked, stage, notes, "
                "created_epoch_ms, updated_epoch_ms FROM abandoned_vehicle_cases "
                "ORDER BY days_parked DESC, created_epoch_ms DESC;"
            ).fetchall()
        all_cases = tuple(
            AbandonedVehicleCase(
                case_id=str(r[0]),
                plate_text=str(r[1]),
                location_slot=str(r[2]),
                days_parked=max(1, int(str(r[3]))),
                stage=_as_stage(str(r[4])),
                notes=str(r[5]),
                created_epoch_ms=max(0, int(str(r[6]))),
                updated_epoch_ms=max(0, int(str(r[7]))),
            )
            for r in rows
        )
        stage_filter = (stage or "").strip().lower()
        filtered = tuple(c for c in all_cases if not stage_filter or c.stage == stage_filter)[
            :clamped
        ]
        return AbandonedSummary(
            flagged_count=sum(1 for c in all_cases if c.stage == "flagged"),
            notice_count=sum(1 for c in all_cases if c.stage == "notice_placed"),
            police_count=sum(1 for c in all_cases if c.stage == "police_notified"),
            towed_count=sum(1 for c in all_cases if c.stage == "towed"),
            cases=filtered,
        )


__all__ = [
    "AbandonedStage",
    "AbandonedSummary",
    "AbandonedVehicleCase",
    "AbandonedVehicleTracker",
]
