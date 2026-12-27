from __future__ import annotations

import threading
import time
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

SlotStatus = Literal["available", "occupied", "reserved", "ev_charging", "maintenance"]
SlotCategory = Literal["standard", "vip", "disabled", "ev"]

_VALID_STATUSES: frozenset[str] = frozenset(
    {"available", "occupied", "reserved", "ev_charging", "maintenance"}
)
_VALID_CATEGORIES: frozenset[str] = frozenset({"standard", "vip", "disabled", "ev"})


class ParkingSlot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    slot_id: str
    floor: str
    zone: str
    category: SlotCategory
    status: SlotStatus
    plate_text: str
    updated_epoch_ms: int = Field(ge=0)


class SlotMapSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_slots: int = Field(ge=0)
    available_count: int = Field(ge=0)
    occupied_count: int = Field(ge=0)
    reserved_count: int = Field(ge=0)
    ev_charging_count: int = Field(ge=0)
    maintenance_count: int = Field(ge=0)
    occupancy_rate: float = Field(ge=0.0, le=1.0)
    floors: tuple[str, ...]
    slots: tuple[ParkingSlot, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _default_seed_slots() -> tuple[tuple[str, str, str, SlotCategory], ...]:
    rows: list[tuple[str, str, str, SlotCategory]] = []
    for idx in range(1, 9):
        rows.append((f"A{idx:02d}", "K1", "A", "standard"))
    for idx in range(9, 11):
        rows.append((f"A{idx:02d}", "K1", "A", "vip"))
    for idx in range(11, 13):
        rows.append((f"A{idx:02d}", "K1", "A", "disabled"))
    for idx in range(1, 9):
        rows.append((f"B{idx:02d}", "K2", "B", "standard"))
    for idx in range(9, 13):
        rows.append((f"B{idx:02d}", "K2", "B", "ev"))
    return tuple(rows)


def _as_category(raw: str) -> SlotCategory:
    val = raw.strip().lower()
    if val == "vip":
        return "vip"
    if val == "disabled":
        return "disabled"
    if val == "ev":
        return "ev"
    return "standard"


def _as_status(raw: str) -> SlotStatus:
    val = raw.strip().lower()
    if val == "occupied":
        return "occupied"
    if val == "reserved":
        return "reserved"
    if val == "ev_charging":
        return "ev_charging"
    if val == "maintenance":
        return "maintenance"
    return "available"


class ParkingSlotMapManager:
    """Dual-dialect persistent interactive parking slot map manager."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema_and_seed()

    def _ensure_schema_and_seed(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS parking_slots ("
                    "slot_id TEXT PRIMARY KEY, "
                    "floor TEXT NOT NULL, "
                    "zone TEXT NOT NULL, "
                    "category TEXT NOT NULL, "
                    "status TEXT NOT NULL, "
                    "plate_text TEXT NOT NULL, "
                    "updated_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE INDEX IF NOT EXISTS idx_parking_slots_floor "
                    "ON parking_slots (floor, slot_id);"
                )
            )
            count_row = conn.execute("SELECT COUNT(*) FROM parking_slots;").fetchone()
            existing = int(count_row[0]) if count_row is not None else 0
            if existing == 0:
                now_ms = int(time.time() * 1000)
                insert_sql = self.engine.adapt_sql(
                    "INSERT INTO parking_slots "
                    "(slot_id, floor, zone, category, status, plate_text, updated_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?);"
                )
                for slot_id, floor, zone, category in _default_seed_slots():
                    conn.execute(
                        insert_sql,
                        (slot_id, floor, zone, category, "available", "", now_ms),
                    )
            conn.commit()

    @staticmethod
    def _row_to_slot(row: tuple[object, ...]) -> ParkingSlot:
        return ParkingSlot(
            slot_id=str(row[0]),
            floor=str(row[1]),
            zone=str(row[2]),
            category=_as_category(str(row[3])),
            status=_as_status(str(row[4])),
            plate_text=str(row[5]),
            updated_epoch_ms=max(0, int(str(row[6]))),
        )

    def _fetch_slot_unlocked(self, conn: object, slot_id: str) -> ParkingSlot:
        clean_id = slot_id.strip().upper()
        exec_fn = conn.execute  # type: ignore[attr-defined]
        row = exec_fn(
            self.engine.adapt_sql(
                "SELECT slot_id, floor, zone, category, status, plate_text, updated_epoch_ms "
                "FROM parking_slots WHERE slot_id = ?;"
            ),
            (clean_id,),
        ).fetchone()
        if row is None:
            raise InvalidInputError(
                f"Unknown parking slot: {clean_id}",
                details={"slot_id": clean_id},
            )
        return self._row_to_slot(tuple(row))

    def list_slots(
        self,
        *,
        floor: str | None = None,
        status: str | None = None,
    ) -> SlotMapSummary:
        with self.engine.connection() as conn:
            all_rows = conn.execute(
                "SELECT slot_id, floor, zone, category, status, plate_text, updated_epoch_ms "
                "FROM parking_slots ORDER BY floor ASC, slot_id ASC;"
            ).fetchall()
        all_slots = tuple(self._row_to_slot(tuple(r)) for r in all_rows)
        floors = tuple(sorted({s.floor for s in all_slots}))
        floor_filter = (floor or "").strip().upper()
        status_filter = (status or "").strip().lower()
        filtered = tuple(
            s
            for s in all_slots
            if (not floor_filter or s.floor.upper() == floor_filter)
            and (not status_filter or s.status == status_filter)
        )
        total = len(all_slots)
        avail = sum(1 for s in all_slots if s.status == "available")
        occ = sum(1 for s in all_slots if s.status == "occupied")
        resv = sum(1 for s in all_slots if s.status == "reserved")
        ev_chg = sum(1 for s in all_slots if s.status == "ev_charging")
        maint = sum(1 for s in all_slots if s.status == "maintenance")
        active_used = occ + resv + ev_chg
        rate = round(active_used / total, 4) if total > 0 else 0.0
        return SlotMapSummary(
            total_slots=total,
            available_count=avail,
            occupied_count=occ,
            reserved_count=resv,
            ev_charging_count=ev_chg,
            maintenance_count=maint,
            occupancy_rate=rate,
            floors=floors,
            slots=filtered,
        )

    def assign_slot(
        self,
        slot_id: str,
        plate_text: str,
        *,
        status: SlotStatus = "occupied",
    ) -> ParkingSlot:
        clean_id = slot_id.strip().upper()
        clean_plate = _normalize_plate(plate_text)
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must have at least 2 characters")
        if status not in ("occupied", "reserved", "ev_charging"):
            raise InvalidInputError(
                f"Unsupported assignment status: {status}",
                details={"status": status},
            )
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            current = self._fetch_slot_unlocked(conn, clean_id)
            if current.status == "maintenance":
                raise InvalidInputError(
                    f"Slot {clean_id} is under maintenance",
                    details={"slot_id": clean_id},
                )
            dup = conn.execute(
                self.engine.adapt_sql(
                    "SELECT slot_id FROM parking_slots "
                    "WHERE plate_text = ? AND slot_id <> ? "
                    "AND status IN ('occupied', 'reserved', 'ev_charging');"
                ),
                (clean_plate, clean_id),
            ).fetchone()
            if dup is not None:
                raise InvalidInputError(
                    f"Plate {clean_plate} is already assigned to slot {dup[0]}",
                    details={"plate_text": clean_plate, "slot_id": str(dup[0])},
                )
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE parking_slots SET status = ?, plate_text = ?, updated_epoch_ms = ? "
                    "WHERE slot_id = ?;"
                ),
                (status, clean_plate, now_ms, clean_id),
            )
            conn.commit()
            return self._fetch_slot_unlocked(conn, clean_id)

    def release_slot(self, slot_id: str) -> ParkingSlot:
        clean_id = slot_id.strip().upper()
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            self._fetch_slot_unlocked(conn, clean_id)
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE parking_slots SET status = 'available', plate_text = '', "
                    "updated_epoch_ms = ? WHERE slot_id = ?;"
                ),
                (now_ms, clean_id),
            )
            conn.commit()
            return self._fetch_slot_unlocked(conn, clean_id)

    def set_slot_status(
        self,
        slot_id: str,
        status: SlotStatus,
        *,
        plate_text: str = "",
    ) -> ParkingSlot:
        clean_id = slot_id.strip().upper()
        if status not in _VALID_STATUSES:
            raise InvalidInputError(f"Invalid slot status: {status}")
        clean_plate = "" if status in ("available", "maintenance") else _normalize_plate(plate_text)
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            self._fetch_slot_unlocked(conn, clean_id)
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE parking_slots SET status = ?, plate_text = ?, updated_epoch_ms = ? "
                    "WHERE slot_id = ?;"
                ),
                (status, clean_plate, now_ms, clean_id),
            )
            conn.commit()
            return self._fetch_slot_unlocked(conn, clean_id)

    def find_plate(self, plate_text: str) -> tuple[ParkingSlot, ...]:
        needle = _normalize_plate(plate_text)
        if not needle:
            return ()
        with self.engine.connection() as conn:
            rows = conn.execute(
                self.engine.adapt_sql(
                    "SELECT slot_id, floor, zone, category, status, plate_text, updated_epoch_ms "
                    "FROM parking_slots WHERE UPPER(plate_text) LIKE ? ORDER BY slot_id ASC;"
                ),
                (f"%{needle}%",),
            ).fetchall()
        return tuple(self._row_to_slot(tuple(r)) for r in rows)


__all__ = [
    "ParkingSlot",
    "ParkingSlotMapManager",
    "SlotCategory",
    "SlotMapSummary",
    "SlotStatus",
]
