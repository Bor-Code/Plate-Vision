import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

ValetStatus = Literal["parked", "requested", "delivered"]


class ValetTicket(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    valet_id: str
    plate_text: str
    country_code: str
    key_slot: str
    park_spot: str
    driver_name: str
    customer_phone: str
    status: ValetStatus
    checked_in_epoch_ms: int = Field(ge=0)
    requested_epoch_ms: int | None = None
    delivered_epoch_ms: int | None = None


class ValetManager:
    """Thread-safe SQLite tracker for valet key slots, parking spots, and vehicle handovers."""

    def __init__(self, db_path: str | Path | None = None, *, max_records: int = 300) -> None:
        self._lock = threading.RLock()
        self._db_path: Path | None = Path(db_path) if db_path is not None else None
        self._max_records = max(20, int(max_records))
        self._tickets: dict[str, ValetTicket] = {}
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
                CREATE TABLE IF NOT EXISTS valet_tickets (
                    valet_id TEXT PRIMARY KEY,
                    plate_text TEXT NOT NULL,
                    country_code TEXT NOT NULL,
                    key_slot TEXT NOT NULL,
                    park_spot TEXT NOT NULL,
                    driver_name TEXT NOT NULL,
                    customer_phone TEXT NOT NULL,
                    status TEXT NOT NULL,
                    checked_in_epoch_ms INTEGER NOT NULL,
                    requested_epoch_ms INTEGER,
                    delivered_epoch_ms INTEGER
                )
                """
            )
            rows = conn.execute(
                """
                SELECT valet_id, plate_text, country_code, key_slot, park_spot, driver_name,
                       customer_phone, status, checked_in_epoch_ms, requested_epoch_ms,
                       delivered_epoch_ms
                FROM valet_tickets
                ORDER BY checked_in_epoch_ms ASC
                """
            ).fetchall()
            conn.commit()
        for row in rows:
            raw_st = str(row[7])
            st: ValetStatus = (
                "delivered"
                if raw_st == "delivered"
                else "requested"
                if raw_st == "requested"
                else "parked"
            )
            rec = ValetTicket(
                valet_id=str(row[0]),
                plate_text=str(row[1]),
                country_code=str(row[2]),
                key_slot=str(row[3]),
                park_spot=str(row[4]),
                driver_name=str(row[5]),
                customer_phone=str(row[6]),
                status=st,
                checked_in_epoch_ms=max(0, int(row[8])),
                requested_epoch_ms=int(row[9]) if row[9] is not None else None,
                delivered_epoch_ms=int(row[10]) if row[10] is not None else None,
            )
            self._tickets[rec.valet_id] = rec
            self._order.append(rec.valet_id)

    def _persist(self, rec: ValetTicket) -> None:
        if self._db_path is None:
            return
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO valet_tickets (
                    valet_id, plate_text, country_code, key_slot, park_spot, driver_name,
                    customer_phone, status, checked_in_epoch_ms, requested_epoch_ms,
                    delivered_epoch_ms
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(valet_id) DO UPDATE SET
                    status = excluded.status,
                    requested_epoch_ms = excluded.requested_epoch_ms,
                    delivered_epoch_ms = excluded.delivered_epoch_ms
                """,
                (
                    rec.valet_id,
                    rec.plate_text,
                    rec.country_code,
                    rec.key_slot,
                    rec.park_spot,
                    rec.driver_name,
                    rec.customer_phone,
                    rec.status,
                    rec.checked_in_epoch_ms,
                    rec.requested_epoch_ms,
                    rec.delivered_epoch_ms,
                ),
            )
            conn.commit()

    def check_in(
        self,
        *,
        plate_text: str,
        country_code: str = "TR",
        key_slot: str = "K-01",
        park_spot: str = "V-01",
        driver_name: str = "Valet Staff",
        customer_phone: str = "",
        timestamp_ms: int | None = None,
    ) -> ValetTicket:
        clean_plate = plate_text.strip().upper()
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must contain at least 2 characters.")
        ts = int(timestamp_ms) if timestamp_ms is not None else int(time.time() * 1000)
        vid = f"VAL-{uuid.uuid4().hex[:6]}".upper()
        rec = ValetTicket(
            valet_id=vid,
            plate_text=clean_plate,
            country_code=country_code.strip().upper() or "TR",
            key_slot=key_slot.strip().upper() or "K-01",
            park_spot=park_spot.strip().upper() or "V-01",
            driver_name=driver_name.strip() or "Valet Staff",
            customer_phone=customer_phone.strip(),
            status="parked",
            checked_in_epoch_ms=max(0, ts),
        )
        with self._lock:
            self._tickets[vid] = rec
            self._order.append(vid)
            if len(self._order) > self._max_records:
                dropped = self._order.pop(0)
                self._tickets.pop(dropped, None)
            self._persist(rec)
            return rec

    def _require(self, valet_id: str) -> ValetTicket:
        clean = valet_id.strip().upper()
        rec = self._tickets.get(clean)
        if rec is None:
            raise InvalidInputError(f"Unknown valet_id: {valet_id}", details={"valet_id": valet_id})
        return rec

    def request_retrieval(
        self,
        valet_id: str,
        *,
        timestamp_ms: int | None = None,
    ) -> ValetTicket:
        ts = int(timestamp_ms) if timestamp_ms is not None else int(time.time() * 1000)
        with self._lock:
            rec = self._require(valet_id)
            updated = rec.model_copy(
                update={
                    "status": "requested",
                    "requested_epoch_ms": max(0, ts),
                }
            )
            self._tickets[rec.valet_id] = updated
            self._persist(updated)
            return updated

    def mark_delivered(
        self,
        valet_id: str,
        *,
        timestamp_ms: int | None = None,
    ) -> ValetTicket:
        ts = int(timestamp_ms) if timestamp_ms is not None else int(time.time() * 1000)
        with self._lock:
            rec = self._require(valet_id)
            updated = rec.model_copy(
                update={
                    "status": "delivered",
                    "delivered_epoch_ms": max(0, ts),
                }
            )
            self._tickets[rec.valet_id] = updated
            self._persist(updated)
            return updated

    def list_tickets(
        self,
        *,
        status: ValetStatus | None = None,
        limit: int = 50,
    ) -> tuple[ValetTicket, ...]:
        bounded = max(1, int(limit))
        with self._lock:
            items = [
                self._tickets[vid]
                for vid in reversed(self._order)
                if vid in self._tickets and (status is None or self._tickets[vid].status == status)
            ]
            return tuple(items[:bounded])


__all__ = [
    "ValetManager",
    "ValetStatus",
    "ValetTicket",
]
