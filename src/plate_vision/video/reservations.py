import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

ReservationStatus = Literal["active", "checked_in", "cancelled", "expired"]


class ParkingReservation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    reservation_id: str
    plate_text: str
    country_code: str
    slot_code: str
    zone_id: str
    holder_name: str
    start_epoch_ms: int = Field(ge=0)
    end_epoch_ms: int = Field(ge=0)
    status: ReservationStatus


class ReservationManager:
    """Thread-safe SQLite manager for plate-based parking slot reservations."""

    def __init__(self, db_path: str | Path | None = None, *, max_records: int = 300) -> None:
        self._lock = threading.RLock()
        self._db_path: Path | None = Path(db_path) if db_path is not None else None
        self._max_records = max(20, int(max_records))
        self._reservations: dict[str, ParkingReservation] = {}
        self._order: list[str] = []
        if self._db_path is not None:
            self._init_and_load_db()

    def _connect(self) -> sqlite3.Connection:
        assert self._db_path is not None
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(str(self._db_path), check_same_thread=False)

    def _init_and_load_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS parking_reservations (
                    reservation_id TEXT PRIMARY KEY,
                    plate_text TEXT NOT NULL,
                    country_code TEXT NOT NULL,
                    slot_code TEXT NOT NULL,
                    zone_id TEXT NOT NULL,
                    holder_name TEXT NOT NULL,
                    start_epoch_ms INTEGER NOT NULL,
                    end_epoch_ms INTEGER NOT NULL,
                    status TEXT NOT NULL
                )
                """
            )
            rows = conn.execute(
                """
                SELECT reservation_id, plate_text, country_code, slot_code, zone_id,
                       holder_name, start_epoch_ms, end_epoch_ms, status
                FROM parking_reservations
                ORDER BY start_epoch_ms ASC
                """
            ).fetchall()
            conn.commit()
        for row in rows:
            raw_status = str(row[8])
            st: ReservationStatus = (
                "checked_in"
                if raw_status == "checked_in"
                else "cancelled"
                if raw_status == "cancelled"
                else "expired"
                if raw_status == "expired"
                else "active"
            )
            rec = ParkingReservation(
                reservation_id=str(row[0]),
                plate_text=str(row[1]),
                country_code=str(row[2]),
                slot_code=str(row[3]),
                zone_id=str(row[4]),
                holder_name=str(row[5]),
                start_epoch_ms=max(0, int(row[6])),
                end_epoch_ms=max(0, int(row[7])),
                status=st,
            )
            self._reservations[rec.reservation_id] = rec
            self._order.append(rec.reservation_id)

    def _persist(self, rec: ParkingReservation) -> None:
        if self._db_path is None:
            return
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO parking_reservations (
                    reservation_id, plate_text, country_code, slot_code, zone_id,
                    holder_name, start_epoch_ms, end_epoch_ms, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(reservation_id) DO UPDATE SET
                    status = excluded.status
                """,
                (
                    rec.reservation_id,
                    rec.plate_text,
                    rec.country_code,
                    rec.slot_code,
                    rec.zone_id,
                    rec.holder_name,
                    rec.start_epoch_ms,
                    rec.end_epoch_ms,
                    rec.status,
                ),
            )
            conn.commit()

    def create_reservation(
        self,
        *,
        plate_text: str,
        country_code: str = "TR",
        slot_code: str = "A-01",
        zone_id: str = "MAIN",
        holder_name: str = "",
        start_epoch_ms: int | None = None,
        end_epoch_ms: int | None = None,
        duration_hours: float = 4.0,
    ) -> ParkingReservation:
        clean_plate = plate_text.strip().upper()
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must contain at least 2 characters.")
        clean_country = country_code.strip().upper() or "TR"
        clean_slot = slot_code.strip().upper() or "A-01"
        clean_zone = zone_id.strip().upper() or "MAIN"
        start_ms = int(start_epoch_ms) if start_epoch_ms is not None else int(time.time() * 1000)
        end_ms = (
            int(end_epoch_ms)
            if end_epoch_ms is not None
            else start_ms + max(1, int(float(duration_hours) * 3_600_000))
        )
        if end_ms <= start_ms:
            raise InvalidInputError("Reservation end_epoch_ms must exceed start_epoch_ms.")
        res_id = f"RES-{uuid.uuid4().hex[:8]}".upper()
        rec = ParkingReservation(
            reservation_id=res_id,
            plate_text=clean_plate,
            country_code=clean_country,
            slot_code=clean_slot,
            zone_id=clean_zone,
            holder_name=holder_name.strip() or "Reserved Driver",
            start_epoch_ms=max(0, start_ms),
            end_epoch_ms=max(0, end_ms),
            status="active",
        )
        with self._lock:
            self._reservations[res_id] = rec
            self._order.append(res_id)
            if len(self._order) > self._max_records:
                dropped = self._order.pop(0)
                self._reservations.pop(dropped, None)
            self._persist(rec)
            return rec

    def find_active_reservation(
        self,
        plate_text: str,
        *,
        country_code: str = "TR",
        at_epoch_ms: int | None = None,
    ) -> ParkingReservation | None:
        clean_plate = plate_text.strip().upper()
        clean_country = country_code.strip().upper() or "TR"
        now_ms = int(at_epoch_ms) if at_epoch_ms is not None else int(time.time() * 1000)
        with self._lock:
            for rid in reversed(self._order):
                rec = self._reservations.get(rid)
                if (
                    rec is not None
                    and rec.status == "active"
                    and rec.plate_text == clean_plate
                    and rec.country_code == clean_country
                    and rec.start_epoch_ms <= now_ms <= rec.end_epoch_ms
                ):
                    return rec
            return None

    def mark_checked_in(self, reservation_id: str) -> ParkingReservation:
        with self._lock:
            rec = self._reservations.get(reservation_id)
            if rec is None:
                raise InvalidInputError(f"Unknown reservation_id: {reservation_id}")
            updated = rec.model_copy(update={"status": "checked_in"})
            self._reservations[reservation_id] = updated
            self._persist(updated)
            return updated

    def cancel_reservation(self, reservation_id: str) -> bool:
        clean = reservation_id.strip().upper()
        with self._lock:
            rec = self._reservations.get(clean)
            if rec is None or rec.status == "cancelled":
                return False
            updated = rec.model_copy(update={"status": "cancelled"})
            self._reservations[clean] = updated
            self._persist(updated)
            return True

    def purge_expired(self, *, now_epoch_ms: int | None = None) -> int:
        now_ms = int(now_epoch_ms) if now_epoch_ms is not None else int(time.time() * 1000)
        changed = 0
        with self._lock:
            for rid in list(self._order):
                rec = self._reservations.get(rid)
                if rec is not None and rec.status == "active" and rec.end_epoch_ms < now_ms:
                    updated = rec.model_copy(update={"status": "expired"})
                    self._reservations[rid] = updated
                    self._persist(updated)
                    changed += 1
        return changed

    def list_reservations(
        self, *, include_inactive: bool = False
    ) -> tuple[ParkingReservation, ...]:
        with self._lock:
            items: list[ParkingReservation] = []
            for rid in reversed(self._order):
                rec = self._reservations.get(rid)
                if rec is None:
                    continue
                if not include_inactive and rec.status != "active":
                    continue
                items.append(rec)
            return tuple(items)


__all__ = [
    "ParkingReservation",
    "ReservationManager",
    "ReservationStatus",
]
