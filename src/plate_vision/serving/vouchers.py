from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

VoucherDiscountType = Literal["free_hours", "percent", "fixed_amount"]


class ParkingVoucher(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str
    partner_name: str
    discount_type: VoucherDiscountType
    discount_value: float = Field(gt=0.0)
    max_uses: int = Field(ge=1)
    used_count: int = Field(ge=0)
    active: bool
    expires_epoch_ms: int | None = None
    created_epoch_ms: int = Field(ge=0)


class VoucherRedemptionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    redemption_id: str
    code: str
    plate_text: str
    base_amount: float = Field(ge=0.0)
    discount_amount: float = Field(ge=0.0)
    final_amount: float = Field(ge=0.0)
    redeemed_epoch_ms: int = Field(ge=0)


class VoucherSystemSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_vouchers: int = Field(ge=0)
    active_vouchers: int = Field(ge=0)
    total_redemptions: int = Field(ge=0)
    total_discount_given: float = Field(ge=0.0)
    vouchers: tuple[ParkingVoucher, ...]
    redemptions: tuple[VoucherRedemptionRecord, ...]


def _normalize_code(code: str) -> str:
    return "".join(code.strip().upper().split())


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_discount_type(raw: str) -> VoucherDiscountType:
    val = raw.strip().lower()
    if val == "percent":
        return "percent"
    if val == "fixed_amount":
        return "fixed_amount"
    return "free_hours"


class ParkingVoucherManager:
    """Dual-dialect parking validation and partner promo voucher manager."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS parking_vouchers ("
                    "code TEXT PRIMARY KEY, "
                    "partner_name TEXT NOT NULL, "
                    "discount_type TEXT NOT NULL, "
                    "discount_value REAL NOT NULL, "
                    "max_uses INTEGER NOT NULL, "
                    "used_count INTEGER NOT NULL, "
                    "active INTEGER NOT NULL, "
                    "expires_epoch_ms INTEGER, "
                    "created_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS voucher_redemptions ("
                    "redemption_id TEXT PRIMARY KEY, "
                    "code TEXT NOT NULL, "
                    "plate_text TEXT NOT NULL, "
                    "base_amount REAL NOT NULL, "
                    "discount_amount REAL NOT NULL, "
                    "final_amount REAL NOT NULL, "
                    "redeemed_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.commit()

    @staticmethod
    def _row_to_voucher(row: tuple[object, ...]) -> ParkingVoucher:
        exp_raw = row[7]
        return ParkingVoucher(
            code=str(row[0]),
            partner_name=str(row[1]),
            discount_type=_as_discount_type(str(row[2])),
            discount_value=float(str(row[3])),
            max_uses=int(str(row[4])),
            used_count=int(str(row[5])),
            active=bool(int(str(row[6]))),
            expires_epoch_ms=int(str(exp_raw)) if exp_raw is not None else None,
            created_epoch_ms=max(0, int(str(row[8]))),
        )

    @staticmethod
    def _row_to_redemption(row: tuple[object, ...]) -> VoucherRedemptionRecord:
        return VoucherRedemptionRecord(
            redemption_id=str(row[0]),
            code=str(row[1]),
            plate_text=str(row[2]),
            base_amount=float(str(row[3])),
            discount_amount=float(str(row[4])),
            final_amount=float(str(row[5])),
            redeemed_epoch_ms=max(0, int(str(row[6]))),
        )

    def create_voucher(
        self,
        *,
        code: str,
        partner_name: str,
        discount_type: VoucherDiscountType,
        discount_value: float,
        max_uses: int = 100,
        expires_epoch_ms: int | None = None,
    ) -> ParkingVoucher:
        clean_code = _normalize_code(code)
        clean_partner = partner_name.strip()
        if len(clean_code) < 3:
            raise InvalidInputError("Voucher code must have at least 3 characters")
        if not clean_partner:
            raise InvalidInputError("partner_name must not be empty")
        if discount_value <= 0.0:
            raise InvalidInputError("discount_value must be > 0")
        if discount_type == "percent" and discount_value > 100.0:
            raise InvalidInputError("percent discount_value must be <= 100")
        if max_uses < 1:
            raise InvalidInputError("max_uses must be >= 1")
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            exists = conn.execute(
                self.engine.adapt_sql("SELECT code FROM parking_vouchers WHERE code = ?;"),
                (clean_code,),
            ).fetchone()
            if exists is not None:
                raise InvalidInputError(f"Voucher code already exists: {clean_code}")
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO parking_vouchers "
                    "(code, partner_name, discount_type, discount_value, max_uses, "
                    "used_count, active, expires_epoch_ms, created_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?, 0, 1, ?, ?);"
                ),
                (
                    clean_code,
                    clean_partner,
                    discount_type,
                    discount_value,
                    max_uses,
                    expires_epoch_ms,
                    now_ms,
                ),
            )
            conn.commit()
        return ParkingVoucher(
            code=clean_code,
            partner_name=clean_partner,
            discount_type=discount_type,
            discount_value=discount_value,
            max_uses=max_uses,
            used_count=0,
            active=True,
            expires_epoch_ms=expires_epoch_ms,
            created_epoch_ms=now_ms,
        )

    def toggle_voucher(self, code: str, *, active: bool) -> ParkingVoucher:
        clean_code = _normalize_code(code)
        with self._lock, self.engine.connection() as conn:
            exists = conn.execute(
                self.engine.adapt_sql("SELECT code FROM parking_vouchers WHERE code = ?;"),
                (clean_code,),
            ).fetchone()
            if exists is None:
                raise InvalidInputError(f"Unknown voucher code: {clean_code}")
            conn.execute(
                self.engine.adapt_sql("UPDATE parking_vouchers SET active = ? WHERE code = ?;"),
                (1 if active else 0, clean_code),
            )
            conn.commit()
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT code, partner_name, discount_type, discount_value, max_uses, "
                    "used_count, active, expires_epoch_ms, created_epoch_ms "
                    "FROM parking_vouchers WHERE code = ?;"
                ),
                (clean_code,),
            ).fetchone()
        assert row is not None
        return self._row_to_voucher(tuple(row))

    def redeem_voucher(
        self,
        *,
        code: str,
        plate_text: str,
        base_amount: float,
        hourly_rate: float = 50.0,
        now_epoch_ms: int | None = None,
    ) -> VoucherRedemptionRecord:
        clean_code = _normalize_code(code)
        clean_plate = _normalize_plate(plate_text)
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must have at least 2 characters")
        if base_amount < 0.0:
            raise InvalidInputError("base_amount must be non-negative")
        now_ms = int(time.time() * 1000) if now_epoch_ms is None else now_epoch_ms
        redemption_id = f"vch-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT code, partner_name, discount_type, discount_value, max_uses, "
                    "used_count, active, expires_epoch_ms, created_epoch_ms "
                    "FROM parking_vouchers WHERE code = ?;"
                ),
                (clean_code,),
            ).fetchone()
            if row is None:
                raise InvalidInputError(f"Unknown voucher code: {clean_code}")
            voucher = self._row_to_voucher(tuple(row))
            if not voucher.active:
                raise InvalidInputError(f"Voucher {clean_code} is inactive")
            if voucher.expires_epoch_ms is not None and now_ms > voucher.expires_epoch_ms:
                raise InvalidInputError(f"Voucher {clean_code} has expired")
            if voucher.used_count >= voucher.max_uses:
                raise InvalidInputError(f"Voucher {clean_code} usage quota exhausted")

            if voucher.discount_type == "percent":
                raw_disc = base_amount * (voucher.discount_value / 100.0)
            elif voucher.discount_type == "free_hours":
                raw_disc = voucher.discount_value * max(0.0, hourly_rate)
            else:
                raw_disc = voucher.discount_value
            discount_amount = round(min(base_amount, max(0.0, raw_disc)), 2)
            final_amount = round(max(0.0, base_amount - discount_amount), 2)

            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE parking_vouchers SET used_count = used_count + 1 WHERE code = ?;"
                ),
                (clean_code,),
            )
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO voucher_redemptions "
                    "(redemption_id, code, plate_text, base_amount, discount_amount, "
                    "final_amount, redeemed_epoch_ms) VALUES (?, ?, ?, ?, ?, ?, ?);"
                ),
                (
                    redemption_id,
                    clean_code,
                    clean_plate,
                    round(base_amount, 2),
                    discount_amount,
                    final_amount,
                    now_ms,
                ),
            )
            conn.commit()
        return VoucherRedemptionRecord(
            redemption_id=redemption_id,
            code=clean_code,
            plate_text=clean_plate,
            base_amount=round(base_amount, 2),
            discount_amount=discount_amount,
            final_amount=final_amount,
            redeemed_epoch_ms=now_ms,
        )

    def summary(self, *, limit: int = 30) -> VoucherSystemSummary:
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            vrows = conn.execute(
                "SELECT code, partner_name, discount_type, discount_value, max_uses, "
                "used_count, active, expires_epoch_ms, created_epoch_ms "
                "FROM parking_vouchers ORDER BY created_epoch_ms DESC;"
            ).fetchall()
            rrows = conn.execute(
                self.engine.adapt_sql(
                    "SELECT redemption_id, code, plate_text, base_amount, discount_amount, "
                    "final_amount, redeemed_epoch_ms FROM voucher_redemptions "
                    "ORDER BY redeemed_epoch_ms DESC LIMIT ?;"
                ),
                (clamped,),
            ).fetchall()
            agg = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(discount_amount), 0.0) FROM voucher_redemptions;"
            ).fetchone()
        vouchers = tuple(self._row_to_voucher(tuple(r)) for r in vrows)
        redemptions = tuple(self._row_to_redemption(tuple(r)) for r in rrows)
        total_redemptions = int(agg[0]) if agg is not None else 0
        total_discount = round(float(agg[1]) if agg is not None else 0.0, 2)
        return VoucherSystemSummary(
            total_vouchers=len(vouchers),
            active_vouchers=sum(1 for v in vouchers if v.active),
            total_redemptions=total_redemptions,
            total_discount_given=total_discount,
            vouchers=vouchers,
            redemptions=redemptions,
        )


__all__ = [
    "ParkingVoucher",
    "ParkingVoucherManager",
    "VoucherDiscountType",
    "VoucherRedemptionRecord",
    "VoucherSystemSummary",
]
