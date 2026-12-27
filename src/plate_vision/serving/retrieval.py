from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

RetrievalStatus = Literal[
    "requested",
    "assigned",
    "preparing",
    "at_gate",
    "handed_over",
    "cancelled",
]


class VehicleRetrievalRequestRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    request_id: str
    plate_text: str
    ticket_code: str
    pickup_gate: str
    valet_runner: str
    status: RetrievalStatus
    eta_minutes: int = Field(ge=0)
    created_epoch_ms: int = Field(ge=0)
    updated_epoch_ms: int = Field(ge=0)


class RetrievalBoardSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    requested_count: int = Field(ge=0)
    active_count: int = Field(ge=0)
    at_gate_count: int = Field(ge=0)
    handed_over_count: int = Field(ge=0)
    requests: tuple[VehicleRetrievalRequestRecord, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_status(raw: str) -> RetrievalStatus:
    val = raw.strip().lower()
    if val == "assigned":
        return "assigned"
    if val == "preparing":
        return "preparing"
    if val == "at_gate":
        return "at_gate"
    if val == "handed_over":
        return "handed_over"
    if val == "cancelled":
        return "cancelled"
    return "requested"


class VehicleRetrievalManager:
    """Dual-dialect valet call-my-car retrieval queue manager."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS vehicle_retrieval_requests ("
                    "request_id TEXT PRIMARY KEY, "
                    "plate_text TEXT NOT NULL, "
                    "ticket_code TEXT NOT NULL, "
                    "pickup_gate TEXT NOT NULL, "
                    "valet_runner TEXT NOT NULL, "
                    "status TEXT NOT NULL, "
                    "eta_minutes INTEGER NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL, "
                    "updated_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.commit()

    @staticmethod
    def _row_to_record(row: tuple[object, ...]) -> VehicleRetrievalRequestRecord:
        return VehicleRetrievalRequestRecord(
            request_id=str(row[0]),
            plate_text=str(row[1]),
            ticket_code=str(row[2]),
            pickup_gate=str(row[3]),
            valet_runner=str(row[4]),
            status=_as_status(str(row[5])),
            eta_minutes=max(0, int(str(row[6]))),
            created_epoch_ms=max(0, int(str(row[7]))),
            updated_epoch_ms=max(0, int(str(row[8]))),
        )

    def create_request(
        self,
        *,
        plate_text: str,
        ticket_code: str = "",
        pickup_gate: str = "Ana Kapi",
        eta_minutes: int = 5,
    ) -> VehicleRetrievalRequestRecord:
        clean_plate = _normalize_plate(plate_text)
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must have at least 2 characters")
        clean_ticket = ticket_code.strip().upper()[:40]
        clean_gate = pickup_gate.strip()[:60] or "Ana Kapi"
        safe_eta = max(0, int(eta_minutes))
        now_ms = int(time.time() * 1000)
        request_id = f"ret-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO vehicle_retrieval_requests "
                    "(request_id, plate_text, ticket_code, pickup_gate, valet_runner, "
                    "status, eta_minutes, created_epoch_ms, updated_epoch_ms) "
                    "VALUES (?, ?, ?, ?, '', 'requested', ?, ?, ?);"
                ),
                (request_id, clean_plate, clean_ticket, clean_gate, safe_eta, now_ms, now_ms),
            )
            conn.commit()
        return VehicleRetrievalRequestRecord(
            request_id=request_id,
            plate_text=clean_plate,
            ticket_code=clean_ticket,
            pickup_gate=clean_gate,
            valet_runner="",
            status="requested",
            eta_minutes=safe_eta,
            created_epoch_ms=now_ms,
            updated_epoch_ms=now_ms,
        )

    def update_request(
        self,
        request_id: str,
        *,
        status: RetrievalStatus,
        valet_runner: str = "",
        eta_minutes: int | None = None,
    ) -> VehicleRetrievalRequestRecord:
        clean_id = request_id.strip()
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT request_id, plate_text, ticket_code, pickup_gate, valet_runner, "
                    "status, eta_minutes, created_epoch_ms, updated_epoch_ms "
                    "FROM vehicle_retrieval_requests WHERE request_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
            if row is None:
                raise InvalidInputError(f"Unknown retrieval request: {clean_id}")
            current = self._row_to_record(tuple(row))
            runner = valet_runner.strip()[:60] or current.valet_runner
            eta = max(0, int(eta_minutes)) if eta_minutes is not None else current.eta_minutes
            if status in ("at_gate", "handed_over"):
                eta = 0
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE vehicle_retrieval_requests "
                    "SET status = ?, valet_runner = ?, eta_minutes = ?, updated_epoch_ms = ? "
                    "WHERE request_id = ?;"
                ),
                (status, runner, eta, now_ms, clean_id),
            )
            conn.commit()
            updated = conn.execute(
                self.engine.adapt_sql(
                    "SELECT request_id, plate_text, ticket_code, pickup_gate, valet_runner, "
                    "status, eta_minutes, created_epoch_ms, updated_epoch_ms "
                    "FROM vehicle_retrieval_requests WHERE request_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
        assert updated is not None
        return self._row_to_record(tuple(updated))

    def summary(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> RetrievalBoardSummary:
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            rows = conn.execute(
                "SELECT request_id, plate_text, ticket_code, pickup_gate, valet_runner, "
                "status, eta_minutes, created_epoch_ms, updated_epoch_ms "
                "FROM vehicle_retrieval_requests ORDER BY created_epoch_ms DESC;"
            ).fetchall()
        all_items = tuple(self._row_to_record(tuple(r)) for r in rows)
        status_filter = (status or "").strip().lower()
        filtered = tuple(r for r in all_items if not status_filter or r.status == status_filter)[
            :clamped
        ]
        return RetrievalBoardSummary(
            requested_count=sum(1 for r in all_items if r.status == "requested"),
            active_count=sum(1 for r in all_items if r.status in ("assigned", "preparing")),
            at_gate_count=sum(1 for r in all_items if r.status == "at_gate"),
            handed_over_count=sum(1 for r in all_items if r.status == "handed_over"),
            requests=filtered,
        )


__all__ = [
    "RetrievalBoardSummary",
    "RetrievalStatus",
    "VehicleRetrievalManager",
    "VehicleRetrievalRequestRecord",
]
