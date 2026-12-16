import hashlib
import sqlite3
import threading
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

TicketStatus = Literal["active", "closed"]


class ParkingTicketRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ticket_code: str
    plate_text: str
    country_code: str
    zone_id: str
    issued_epoch_ms: int = Field(ge=0)
    status: TicketStatus
    closed_epoch_ms: int | None = None
    fee_amount: float = Field(default=0.0, ge=0.0)
    currency: str = "TRY"


def render_ticket_qr_svg(ticket_code: str, *, size_px: int = 126) -> str:
    """Render a deterministic 21x21 QR-style finder + SHA-256 matrix SVG for a ticket code."""
    digest = hashlib.sha256(ticket_code.encode("utf-8")).digest()
    modules = 21
    cell = max(3, int(size_px // modules))
    total = cell * modules

    def _in_finder(r: int, c: int) -> bool:
        return (r < 7 and c < 7) or (r < 7 and c >= modules - 7) or (r >= modules - 7 and c < 7)

    def _finder_on(r: int, c: int) -> bool:
        lr = r if r < 7 else r - (modules - 7)
        lc = c if c < 7 else c - (modules - 7)
        if lr in (0, 6) or lc in (0, 6):
            return True
        return 2 <= lr <= 4 and 2 <= lc <= 4

    rects: list[str] = []
    bit_idx = 0
    for r in range(modules):
        for c in range(modules):
            if _in_finder(r, c):
                on = _finder_on(r, c)
            else:
                byte_val = digest[(bit_idx // 8) % len(digest)]
                on = bool((byte_val >> (bit_idx % 8)) & 1)
                bit_idx += 1
            if on:
                rects.append(
                    f'<rect x="{c * cell}" y="{r * cell}" width="{cell}" height="{cell}"/>'
                )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" '
        f'width="{total}" height="{total}" role="img" aria-label="Ticket QR {ticket_code}">'
        f'<rect width="{total}" height="{total}" fill="#ffffff"/>'
        f'<g fill="#0f172a">{"".join(rects)}</g>'
        f"</svg>"
    )


class ParkingTicketManager:
    """Thread-safe SQLite store for QR parking entry tickets and checkout verification."""

    def __init__(self, db_path: str | Path | None = None, *, max_records: int = 300) -> None:
        self._lock = threading.RLock()
        self._db_path: Path | None = Path(db_path) if db_path is not None else None
        self._max_records = max(20, int(max_records))
        self._tickets: dict[str, ParkingTicketRecord] = {}
        self._order: list[str] = []
        self._seq = 1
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
                CREATE TABLE IF NOT EXISTS parking_tickets (
                    ticket_code TEXT PRIMARY KEY,
                    plate_text TEXT NOT NULL,
                    country_code TEXT NOT NULL,
                    zone_id TEXT NOT NULL,
                    issued_epoch_ms INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    closed_epoch_ms INTEGER,
                    fee_amount REAL NOT NULL,
                    currency TEXT NOT NULL
                )
                """
            )
            rows = conn.execute(
                """
                SELECT ticket_code, plate_text, country_code, zone_id, issued_epoch_ms,
                       status, closed_epoch_ms, fee_amount, currency
                FROM parking_tickets
                ORDER BY issued_epoch_ms ASC
                """
            ).fetchall()
            conn.commit()
        for row in rows:
            st: TicketStatus = "closed" if str(row[5]) == "closed" else "active"
            rec = ParkingTicketRecord(
                ticket_code=str(row[0]),
                plate_text=str(row[1]),
                country_code=str(row[2]),
                zone_id=str(row[3]),
                issued_epoch_ms=max(0, int(row[4])),
                status=st,
                closed_epoch_ms=int(row[6]) if row[6] is not None else None,
                fee_amount=max(0.0, float(row[7])),
                currency=str(row[8]),
            )
            self._tickets[rec.ticket_code] = rec
            self._order.append(rec.ticket_code)
            self._seq += 1

    def _persist(self, rec: ParkingTicketRecord) -> None:
        if self._db_path is None:
            return
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO parking_tickets (
                    ticket_code, plate_text, country_code, zone_id, issued_epoch_ms,
                    status, closed_epoch_ms, fee_amount, currency
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(ticket_code) DO UPDATE SET
                    status = excluded.status,
                    closed_epoch_ms = excluded.closed_epoch_ms,
                    fee_amount = excluded.fee_amount
                """,
                (
                    rec.ticket_code,
                    rec.plate_text,
                    rec.country_code,
                    rec.zone_id,
                    rec.issued_epoch_ms,
                    rec.status,
                    rec.closed_epoch_ms,
                    rec.fee_amount,
                    rec.currency,
                ),
            )
            conn.commit()

    def issue_ticket(
        self,
        *,
        plate_text: str,
        country_code: str = "TR",
        zone_id: str = "MAIN",
        issued_epoch_ms: int | None = None,
    ) -> ParkingTicketRecord:
        clean_plate = plate_text.strip().upper()
        clean_country = country_code.strip().upper() or "TR"
        clean_zone = zone_id.strip().upper() or "MAIN"
        ts = int(issued_epoch_ms) if issued_epoch_ms is not None else int(time.time() * 1000)
        with self._lock:
            existing = self.find_active_by_plate(clean_plate, country_code=clean_country)
            if existing is not None:
                return existing
            token = hashlib.sha1(
                f"{clean_plate}:{ts}:{self._seq}".encode(),
                usedforsecurity=False,
            ).hexdigest()[:6]
            code = f"PV-{clean_plate[:6]}-{token}".upper()
            rec = ParkingTicketRecord(
                ticket_code=code,
                plate_text=clean_plate,
                country_code=clean_country,
                zone_id=clean_zone,
                issued_epoch_ms=max(0, ts),
                status="active",
            )
            self._seq += 1
            self._tickets[code] = rec
            self._order.append(code)
            if len(self._order) > self._max_records:
                dropped = self._order.pop(0)
                self._tickets.pop(dropped, None)
            self._persist(rec)
            return rec

    def get_ticket(self, ticket_code: str) -> ParkingTicketRecord:
        clean = ticket_code.strip().upper()
        with self._lock:
            rec = self._tickets.get(clean)
            if rec is None:
                raise InvalidInputError(
                    f"Unknown ticket_code: {ticket_code}",
                    details={"ticket_code": ticket_code},
                )
            return rec

    def find_active_by_plate(
        self,
        plate_text: str,
        *,
        country_code: str = "TR",
    ) -> ParkingTicketRecord | None:
        clean_plate = plate_text.strip().upper()
        clean_country = country_code.strip().upper() or "TR"
        with self._lock:
            for code in reversed(self._order):
                rec = self._tickets.get(code)
                if (
                    rec is not None
                    and rec.status == "active"
                    and rec.plate_text == clean_plate
                    and rec.country_code == clean_country
                ):
                    return rec
            return None

    def close_ticket(
        self,
        ticket_code: str,
        *,
        closed_epoch_ms: int,
        fee_amount: float,
    ) -> ParkingTicketRecord:
        clean = ticket_code.strip().upper()
        with self._lock:
            current = self.get_ticket(clean)
            updated = current.model_copy(
                update={
                    "status": "closed",
                    "closed_epoch_ms": max(0, int(closed_epoch_ms)),
                    "fee_amount": max(0.0, round(float(fee_amount), 2)),
                }
            )
            self._tickets[clean] = updated
            self._persist(updated)
            return updated

    def list_tickets(self, *, limit: int = 30) -> tuple[ParkingTicketRecord, ...]:
        bounded = max(1, int(limit))
        with self._lock:
            recent_codes = list(reversed(self._order[-bounded:]))
            return tuple(self._tickets[c] for c in recent_codes if c in self._tickets)


__all__ = [
    "ParkingTicketManager",
    "ParkingTicketRecord",
    "TicketStatus",
    "render_ticket_qr_svg",
]
