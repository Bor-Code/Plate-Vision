from __future__ import annotations

import json
import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

DamageZone = Literal[
    "front_bumper",
    "rear_bumper",
    "left_side",
    "right_side",
    "hood",
    "roof",
    "windshield",
    "wheel",
]
DamageSeverity = Literal["minor_scratch", "dent", "crack", "missing_part"]
LostFoundStatus = Literal["found", "claimed", "disposed"]


class VehicleIntakeInspection(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    inspection_id: str
    plate_text: str
    inspector: str
    damaged_zones: tuple[str, ...]
    severity: DamageSeverity
    notes: str
    created_epoch_ms: int = Field(ge=0)


class LostFoundItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    item_id: str
    title: str
    category: str
    location_found: str
    plate_text: str
    status: LostFoundStatus
    claimed_by: str
    notes: str
    created_epoch_ms: int = Field(ge=0)
    updated_epoch_ms: int = Field(ge=0)


class InspectionsAndLostFoundSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_inspections: int = Field(ge=0)
    total_lost_items: int = Field(ge=0)
    open_lost_items: int = Field(ge=0)
    claimed_lost_items: int = Field(ge=0)
    inspections: tuple[VehicleIntakeInspection, ...]
    lost_items: tuple[LostFoundItem, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_severity(raw: str) -> DamageSeverity:
    val = raw.strip().lower()
    if val == "dent":
        return "dent"
    if val == "crack":
        return "crack"
    if val == "missing_part":
        return "missing_part"
    return "minor_scratch"


def _as_lost_status(raw: str) -> LostFoundStatus:
    val = raw.strip().lower()
    if val == "claimed":
        return "claimed"
    if val == "disposed":
        return "disposed"
    return "found"


class InspectionAndLostFoundManager:
    """Dual-dialect vehicle intake damage log and lost-and-found tracker."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS vehicle_intake_inspections ("
                    "inspection_id TEXT PRIMARY KEY, "
                    "plate_text TEXT NOT NULL, "
                    "inspector TEXT NOT NULL, "
                    "damaged_zones_json TEXT NOT NULL, "
                    "severity TEXT NOT NULL, "
                    "notes TEXT NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS lost_found_items ("
                    "item_id TEXT PRIMARY KEY, "
                    "title TEXT NOT NULL, "
                    "category TEXT NOT NULL, "
                    "location_found TEXT NOT NULL, "
                    "plate_text TEXT NOT NULL, "
                    "status TEXT NOT NULL, "
                    "claimed_by TEXT NOT NULL, "
                    "notes TEXT NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL, "
                    "updated_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.commit()

    @staticmethod
    def _row_to_inspection(row: tuple[object, ...]) -> VehicleIntakeInspection:
        zones_raw = json.loads(str(row[3])) if row[3] else []
        zones = tuple(str(z) for z in zones_raw) if isinstance(zones_raw, list) else ()
        return VehicleIntakeInspection(
            inspection_id=str(row[0]),
            plate_text=str(row[1]),
            inspector=str(row[2]),
            damaged_zones=zones,
            severity=_as_severity(str(row[4])),
            notes=str(row[5]),
            created_epoch_ms=max(0, int(str(row[6]))),
        )

    @staticmethod
    def _row_to_item(row: tuple[object, ...]) -> LostFoundItem:
        return LostFoundItem(
            item_id=str(row[0]),
            title=str(row[1]),
            category=str(row[2]),
            location_found=str(row[3]),
            plate_text=str(row[4]),
            status=_as_lost_status(str(row[5])),
            claimed_by=str(row[6]),
            notes=str(row[7]),
            created_epoch_ms=max(0, int(str(row[8]))),
            updated_epoch_ms=max(0, int(str(row[9]))),
        )

    def record_inspection(
        self,
        *,
        plate_text: str,
        inspector: str,
        damaged_zones: tuple[str, ...],
        severity: DamageSeverity,
        notes: str = "",
    ) -> VehicleIntakeInspection:
        clean_plate = _normalize_plate(plate_text)
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must have at least 2 characters")
        clean_inspector = inspector.strip() or "operator"
        clean_zones = tuple(sorted({z.strip().lower() for z in damaged_zones if z.strip()}))
        clean_notes = notes.strip()[:300]
        now_ms = int(time.time() * 1000)
        inspection_id = f"ins-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO vehicle_intake_inspections "
                    "(inspection_id, plate_text, inspector, damaged_zones_json, severity, "
                    "notes, created_epoch_ms) VALUES (?, ?, ?, ?, ?, ?, ?);"
                ),
                (
                    inspection_id,
                    clean_plate,
                    clean_inspector,
                    json.dumps(list(clean_zones)),
                    severity,
                    clean_notes,
                    now_ms,
                ),
            )
            conn.commit()
        return VehicleIntakeInspection(
            inspection_id=inspection_id,
            plate_text=clean_plate,
            inspector=clean_inspector,
            damaged_zones=clean_zones,
            severity=severity,
            notes=clean_notes,
            created_epoch_ms=now_ms,
        )

    def list_inspections(
        self,
        *,
        plate_query: str = "",
        limit: int = 50,
    ) -> tuple[VehicleIntakeInspection, ...]:
        clamped = max(1, min(limit, 200))
        needle = _normalize_plate(plate_query)
        with self.engine.connection() as conn:
            if needle:
                rows = conn.execute(
                    self.engine.adapt_sql(
                        "SELECT inspection_id, plate_text, inspector, damaged_zones_json, "
                        "severity, notes, created_epoch_ms FROM vehicle_intake_inspections "
                        "WHERE UPPER(plate_text) LIKE ? ORDER BY created_epoch_ms DESC LIMIT ?;"
                    ),
                    (f"%{needle}%", clamped),
                ).fetchall()
            else:
                rows = conn.execute(
                    self.engine.adapt_sql(
                        "SELECT inspection_id, plate_text, inspector, damaged_zones_json, "
                        "severity, notes, created_epoch_ms FROM vehicle_intake_inspections "
                        "ORDER BY created_epoch_ms DESC LIMIT ?;"
                    ),
                    (clamped,),
                ).fetchall()
        return tuple(self._row_to_inspection(tuple(r)) for r in rows)

    def report_lost_item(
        self,
        *,
        title: str,
        category: str,
        location_found: str,
        plate_text: str = "",
        notes: str = "",
    ) -> LostFoundItem:
        clean_title = title.strip()
        clean_loc = location_found.strip()
        if not clean_title:
            raise InvalidInputError("title must not be empty")
        if not clean_loc:
            raise InvalidInputError("location_found must not be empty")
        clean_cat = category.strip() or "other"
        clean_plate = _normalize_plate(plate_text)
        clean_notes = notes.strip()[:300]
        now_ms = int(time.time() * 1000)
        item_id = f"lst-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO lost_found_items "
                    "(item_id, title, category, location_found, plate_text, status, "
                    "claimed_by, notes, created_epoch_ms, updated_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?, 'found', '', ?, ?, ?);"
                ),
                (
                    item_id,
                    clean_title,
                    clean_cat,
                    clean_loc,
                    clean_plate,
                    clean_notes,
                    now_ms,
                    now_ms,
                ),
            )
            conn.commit()
        return LostFoundItem(
            item_id=item_id,
            title=clean_title,
            category=clean_cat,
            location_found=clean_loc,
            plate_text=clean_plate,
            status="found",
            claimed_by="",
            notes=clean_notes,
            created_epoch_ms=now_ms,
            updated_epoch_ms=now_ms,
        )

    def update_lost_item_status(
        self,
        item_id: str,
        *,
        status: LostFoundStatus,
        claimed_by: str = "",
        notes: str = "",
    ) -> LostFoundItem:
        clean_id = item_id.strip()
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT item_id, title, category, location_found, plate_text, status, "
                    "claimed_by, notes, created_epoch_ms, updated_epoch_ms "
                    "FROM lost_found_items WHERE item_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
            if row is None:
                raise InvalidInputError(f"Unknown lost-and-found item: {clean_id}")
            current = self._row_to_item(tuple(row))
            new_claimer = claimed_by.strip() or current.claimed_by
            new_notes = notes.strip()[:300] if notes.strip() else current.notes
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE lost_found_items SET status = ?, claimed_by = ?, notes = ?, "
                    "updated_epoch_ms = ? WHERE item_id = ?;"
                ),
                (status, new_claimer, new_notes, now_ms, clean_id),
            )
            conn.commit()
            updated = conn.execute(
                self.engine.adapt_sql(
                    "SELECT item_id, title, category, location_found, plate_text, status, "
                    "claimed_by, notes, created_epoch_ms, updated_epoch_ms "
                    "FROM lost_found_items WHERE item_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
        assert updated is not None
        return self._row_to_item(tuple(updated))

    def summary(
        self,
        *,
        plate_query: str = "",
        limit: int = 50,
    ) -> InspectionsAndLostFoundSummary:
        inspections = self.list_inspections(plate_query=plate_query, limit=limit)
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            irows = conn.execute(
                self.engine.adapt_sql(
                    "SELECT item_id, title, category, location_found, plate_text, status, "
                    "claimed_by, notes, created_epoch_ms, updated_epoch_ms "
                    "FROM lost_found_items ORDER BY created_epoch_ms DESC LIMIT ?;"
                ),
                (clamped,),
            ).fetchall()
            icnt = conn.execute("SELECT COUNT(*) FROM vehicle_intake_inspections;").fetchone()
            lcnt = conn.execute("SELECT COUNT(*) FROM lost_found_items;").fetchone()
            ocnt = conn.execute(
                "SELECT COUNT(*) FROM lost_found_items WHERE status = 'found';"
            ).fetchone()
            ccnt = conn.execute(
                "SELECT COUNT(*) FROM lost_found_items WHERE status = 'claimed';"
            ).fetchone()
        items = tuple(self._row_to_item(tuple(r)) for r in irows)
        return InspectionsAndLostFoundSummary(
            total_inspections=int(icnt[0]) if icnt is not None else 0,
            total_lost_items=int(lcnt[0]) if lcnt is not None else 0,
            open_lost_items=int(ocnt[0]) if ocnt is not None else 0,
            claimed_lost_items=int(ccnt[0]) if ccnt is not None else 0,
            inspections=inspections,
            lost_items=items,
        )


__all__ = [
    "DamageSeverity",
    "DamageZone",
    "InspectionAndLostFoundManager",
    "InspectionsAndLostFoundSummary",
    "LostFoundItem",
    "LostFoundStatus",
    "VehicleIntakeInspection",
]
