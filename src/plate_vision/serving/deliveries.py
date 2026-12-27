from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

DeliveryType = Literal["courier", "cargo", "maintenance_vendor", "food_delivery"]
DeliveryPassStatus = Literal["active", "completed", "overstay"]


class DeliveryFastPass(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    pass_id: str
    plate_text: str
    company_name: str
    delivery_type: DeliveryType
    target_block: str
    allowed_minutes: int = Field(ge=5)
    status: DeliveryPassStatus
    overstay_minutes: int = Field(ge=0)
    issued_epoch_ms: int = Field(ge=0)
    expires_epoch_ms: int = Field(ge=0)
    completed_epoch_ms: int | None = None


class DeliveryBoardSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    active_count: int = Field(ge=0)
    overstay_count: int = Field(ge=0)
    completed_count: int = Field(ge=0)
    passes: tuple[DeliveryFastPass, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_delivery_type(raw: str) -> DeliveryType:
    val = raw.strip().lower()
    if val == "cargo":
        return "cargo"
    if val == "maintenance_vendor":
        return "maintenance_vendor"
    if val == "food_delivery":
        return "food_delivery"
    return "courier"


class DeliveryFastPassManager:
    """Dual-dialect delivery, courier, and vendor fast-pass gate manager."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS delivery_fast_passes ("
                    "pass_id TEXT PRIMARY KEY, "
                    "plate_text TEXT NOT NULL, "
                    "company_name TEXT NOT NULL, "
                    "delivery_type TEXT NOT NULL, "
                    "target_block TEXT NOT NULL, "
                    "allowed_minutes INTEGER NOT NULL, "
                    "status TEXT NOT NULL, "
                    "issued_epoch_ms INTEGER NOT NULL, "
                    "expires_epoch_ms INTEGER NOT NULL, "
                    "completed_epoch_ms INTEGER"
                    ");"
                )
            )
            conn.commit()

    @staticmethod
    def _row_to_pass(row: tuple[object, ...], *, now_ms: int) -> DeliveryFastPass:
        raw_status = str(row[6]).strip().lower()
        issued = max(0, int(str(row[7])))
        expires = max(0, int(str(row[8])))
        completed = int(str(row[9])) if row[9] is not None else None
        if raw_status == "completed":
            status: DeliveryPassStatus = "completed"
            overstay_min = 0
        elif now_ms > expires:
            status = "overstay"
            overstay_min = max(1, (now_ms - expires) // 60_000)
        else:
            status = "active"
            overstay_min = 0
        return DeliveryFastPass(
            pass_id=str(row[0]),
            plate_text=str(row[1]),
            company_name=str(row[2]),
            delivery_type=_as_delivery_type(str(row[3])),
            target_block=str(row[4]),
            allowed_minutes=max(5, int(str(row[5]))),
            status=status,
            overstay_minutes=overstay_min,
            issued_epoch_ms=issued,
            expires_epoch_ms=expires,
            completed_epoch_ms=completed,
        )

    def issue_pass(
        self,
        *,
        plate_text: str,
        company_name: str,
        delivery_type: DeliveryType,
        target_block: str,
        allowed_minutes: int = 30,
        now_epoch_ms: int | None = None,
    ) -> DeliveryFastPass:
        clean_plate = _normalize_plate(plate_text)
        clean_company = company_name.strip()[:80]
        clean_block = target_block.strip()[:40] or "A Blok"
        if len(clean_plate) < 2 or not clean_company:
            raise InvalidInputError("plate_text and company_name are required")
        safe_min = max(5, min(int(allowed_minutes), 240))
        now_ms = int(time.time() * 1000) if now_epoch_ms is None else now_epoch_ms
        expires_ms = now_ms + safe_min * 60_000
        pass_id = f"dlv-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO delivery_fast_passes "
                    "(pass_id, plate_text, company_name, delivery_type, target_block, "
                    "allowed_minutes, status, issued_epoch_ms, expires_epoch_ms, "
                    "completed_epoch_ms) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?, NULL);"
                ),
                (
                    pass_id,
                    clean_plate,
                    clean_company,
                    delivery_type,
                    clean_block,
                    safe_min,
                    now_ms,
                    expires_ms,
                ),
            )
            conn.commit()
        return DeliveryFastPass(
            pass_id=pass_id,
            plate_text=clean_plate,
            company_name=clean_company,
            delivery_type=delivery_type,
            target_block=clean_block,
            allowed_minutes=safe_min,
            status="active",
            overstay_minutes=0,
            issued_epoch_ms=now_ms,
            expires_epoch_ms=expires_ms,
            completed_epoch_ms=None,
        )

    def complete_pass(
        self,
        pass_id: str,
        *,
        now_epoch_ms: int | None = None,
    ) -> DeliveryFastPass:
        clean_id = pass_id.strip()
        now_ms = int(time.time() * 1000) if now_epoch_ms is None else now_epoch_ms
        with self._lock, self.engine.connection() as conn:
            exists = conn.execute(
                self.engine.adapt_sql(
                    "SELECT pass_id FROM delivery_fast_passes WHERE pass_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
            if exists is None:
                raise InvalidInputError(f"Unknown delivery pass: {clean_id}")
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE delivery_fast_passes SET status = 'completed', "
                    "completed_epoch_ms = ? WHERE pass_id = ?;"
                ),
                (now_ms, clean_id),
            )
            conn.commit()
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT pass_id, plate_text, company_name, delivery_type, target_block, "
                    "allowed_minutes, status, issued_epoch_ms, expires_epoch_ms, "
                    "completed_epoch_ms FROM delivery_fast_passes WHERE pass_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
        assert row is not None
        return self._row_to_pass(tuple(row), now_ms=now_ms)

    def summary(
        self,
        *,
        now_epoch_ms: int | None = None,
        limit: int = 50,
    ) -> DeliveryBoardSummary:
        now_ms = int(time.time() * 1000) if now_epoch_ms is None else now_epoch_ms
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            rows = conn.execute(
                "SELECT pass_id, plate_text, company_name, delivery_type, target_block, "
                "allowed_minutes, status, issued_epoch_ms, expires_epoch_ms, "
                "completed_epoch_ms FROM delivery_fast_passes ORDER BY issued_epoch_ms DESC;"
            ).fetchall()
        all_passes = tuple(self._row_to_pass(tuple(r), now_ms=now_ms) for r in rows)
        return DeliveryBoardSummary(
            active_count=sum(1 for p in all_passes if p.status == "active"),
            overstay_count=sum(1 for p in all_passes if p.status == "overstay"),
            completed_count=sum(1 for p in all_passes if p.status == "completed"),
            passes=all_passes[:clamped],
        )


__all__ = [
    "DeliveryBoardSummary",
    "DeliveryFastPass",
    "DeliveryFastPassManager",
    "DeliveryPassStatus",
    "DeliveryType",
]
