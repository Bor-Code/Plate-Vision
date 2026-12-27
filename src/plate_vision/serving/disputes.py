from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

DisputeReason = Literal[
    "plate_misread",
    "barrier_delay",
    "tariff_error",
    "double_charge",
    "voucher_not_applied",
]
DisputeStatus = Literal["open", "approved_refund", "rejected"]


class FeeDisputeRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    dispute_id: str
    plate_text: str
    reason: DisputeReason
    charged_amount: float = Field(gt=0.0)
    requested_refund: float = Field(gt=0.0)
    approved_refund: float = Field(ge=0.0)
    status: DisputeStatus
    description: str
    reviewer: str
    resolution_note: str
    created_epoch_ms: int = Field(ge=0)
    resolved_epoch_ms: int | None = None


class FeeDisputeSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    open_count: int = Field(ge=0)
    approved_count: int = Field(ge=0)
    rejected_count: int = Field(ge=0)
    total_refunded: float = Field(ge=0.0)
    disputes: tuple[FeeDisputeRecord, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_reason(raw: str) -> DisputeReason:
    val = raw.strip().lower()
    if val == "barrier_delay":
        return "barrier_delay"
    if val == "tariff_error":
        return "tariff_error"
    if val == "double_charge":
        return "double_charge"
    if val == "voucher_not_applied":
        return "voucher_not_applied"
    return "plate_misread"


def _as_status(raw: str) -> DisputeStatus:
    val = raw.strip().lower()
    if val == "approved_refund":
        return "approved_refund"
    if val == "rejected":
        return "rejected"
    return "open"


class FeeDisputeManager:
    """Dual-dialect parking fee dispute and refund resolution manager."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS fee_disputes ("
                    "dispute_id TEXT PRIMARY KEY, "
                    "plate_text TEXT NOT NULL, "
                    "reason TEXT NOT NULL, "
                    "charged_amount REAL NOT NULL, "
                    "requested_refund REAL NOT NULL, "
                    "approved_refund REAL NOT NULL, "
                    "status TEXT NOT NULL, "
                    "description TEXT NOT NULL, "
                    "reviewer TEXT NOT NULL, "
                    "resolution_note TEXT NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL, "
                    "resolved_epoch_ms INTEGER"
                    ");"
                )
            )
            conn.commit()

    @staticmethod
    def _row_to_record(row: tuple[object, ...]) -> FeeDisputeRecord:
        res_raw = row[11]
        return FeeDisputeRecord(
            dispute_id=str(row[0]),
            plate_text=str(row[1]),
            reason=_as_reason(str(row[2])),
            charged_amount=float(str(row[3])),
            requested_refund=float(str(row[4])),
            approved_refund=float(str(row[5])),
            status=_as_status(str(row[6])),
            description=str(row[7]),
            reviewer=str(row[8]),
            resolution_note=str(row[9]),
            created_epoch_ms=max(0, int(str(row[10]))),
            resolved_epoch_ms=int(str(res_raw)) if res_raw is not None else None,
        )

    def open_dispute(
        self,
        *,
        plate_text: str,
        reason: DisputeReason,
        charged_amount: float,
        requested_refund: float,
        description: str = "",
    ) -> FeeDisputeRecord:
        clean_plate = _normalize_plate(plate_text)
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must have at least 2 characters")
        if charged_amount <= 0.0 or requested_refund <= 0.0:
            raise InvalidInputError("charged_amount and requested_refund must be > 0")
        if requested_refund > charged_amount:
            raise InvalidInputError("requested_refund cannot exceed charged_amount")
        dispute_id = f"dsp-{uuid.uuid4().hex[:10]}"
        now_ms = int(time.time() * 1000)
        clean_desc = description.strip()[:300]
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO fee_disputes "
                    "(dispute_id, plate_text, reason, charged_amount, requested_refund, "
                    "approved_refund, status, description, reviewer, resolution_note, "
                    "created_epoch_ms, resolved_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?, 0.0, 'open', ?, '', '', ?, NULL);"
                ),
                (
                    dispute_id,
                    clean_plate,
                    reason,
                    round(charged_amount, 2),
                    round(requested_refund, 2),
                    clean_desc,
                    now_ms,
                ),
            )
            conn.commit()
        return FeeDisputeRecord(
            dispute_id=dispute_id,
            plate_text=clean_plate,
            reason=reason,
            charged_amount=round(charged_amount, 2),
            requested_refund=round(requested_refund, 2),
            approved_refund=0.0,
            status="open",
            description=clean_desc,
            reviewer="",
            resolution_note="",
            created_epoch_ms=now_ms,
            resolved_epoch_ms=None,
        )

    def resolve_dispute(
        self,
        dispute_id: str,
        *,
        status: Literal["approved_refund", "rejected"],
        approved_refund: float = 0.0,
        reviewer: str = "admin",
        resolution_note: str = "",
    ) -> FeeDisputeRecord:
        clean_id = dispute_id.strip()
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT dispute_id, plate_text, reason, charged_amount, requested_refund, "
                    "approved_refund, status, description, reviewer, resolution_note, "
                    "created_epoch_ms, resolved_epoch_ms FROM fee_disputes WHERE dispute_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
            if row is None:
                raise InvalidInputError(f"Unknown fee dispute: {clean_id}")
            current = self._row_to_record(tuple(row))
            if status == "approved_refund":
                final_refund = round(min(current.charged_amount, max(0.0, approved_refund)), 2)
            else:
                final_refund = 0.0
            clean_reviewer = reviewer.strip()[:60] or "admin"
            clean_note = resolution_note.strip()[:240]
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE fee_disputes SET status = ?, approved_refund = ?, reviewer = ?, "
                    "resolution_note = ?, resolved_epoch_ms = ? WHERE dispute_id = ?;"
                ),
                (status, final_refund, clean_reviewer, clean_note, now_ms, clean_id),
            )
            conn.commit()
            updated = conn.execute(
                self.engine.adapt_sql(
                    "SELECT dispute_id, plate_text, reason, charged_amount, requested_refund, "
                    "approved_refund, status, description, reviewer, resolution_note, "
                    "created_epoch_ms, resolved_epoch_ms FROM fee_disputes WHERE dispute_id = ?;"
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
    ) -> FeeDisputeSummary:
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            rows = conn.execute(
                "SELECT dispute_id, plate_text, reason, charged_amount, requested_refund, "
                "approved_refund, status, description, reviewer, resolution_note, "
                "created_epoch_ms, resolved_epoch_ms FROM fee_disputes "
                "ORDER BY created_epoch_ms DESC;"
            ).fetchall()
        all_items = tuple(self._row_to_record(tuple(r)) for r in rows)
        status_filter = (status or "").strip().lower()
        filtered = tuple(d for d in all_items if not status_filter or d.status == status_filter)[
            :clamped
        ]
        return FeeDisputeSummary(
            open_count=sum(1 for d in all_items if d.status == "open"),
            approved_count=sum(1 for d in all_items if d.status == "approved_refund"),
            rejected_count=sum(1 for d in all_items if d.status == "rejected"),
            total_refunded=round(
                sum(d.approved_refund for d in all_items if d.status == "approved_refund"), 2
            ),
            disputes=filtered,
        )


__all__ = [
    "DisputeReason",
    "DisputeStatus",
    "FeeDisputeManager",
    "FeeDisputeRecord",
    "FeeDisputeSummary",
]
