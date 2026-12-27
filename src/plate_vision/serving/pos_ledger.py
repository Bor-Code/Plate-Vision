from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

PaymentMethod = Literal["cash", "card", "hgs", "corporate"]


class PosPaymentEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    payment_id: str
    plate_text: str
    amount: float = Field(gt=0.0)
    method: PaymentMethod
    category: str
    operator_name: str
    reference: str
    created_epoch_ms: int = Field(ge=0)


class CashReconciliationReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    reconciliation_id: str
    operator_name: str
    expected_cash: float = Field(ge=0.0)
    counted_cash: float = Field(ge=0.0)
    variance: float
    note: str
    created_epoch_ms: int = Field(ge=0)


class PosLedgerSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_collected: float = Field(ge=0.0)
    cash_total: float = Field(ge=0.0)
    card_total: float = Field(ge=0.0)
    hgs_total: float = Field(ge=0.0)
    corporate_total: float = Field(ge=0.0)
    payment_count: int = Field(ge=0)
    payments: tuple[PosPaymentEntry, ...]
    reconciliations: tuple[CashReconciliationReport, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_method(raw: str) -> PaymentMethod:
    val = raw.strip().lower()
    if val == "card":
        return "card"
    if val == "hgs":
        return "hgs"
    if val == "corporate":
        return "corporate"
    return "cash"


class PosLedgerManager:
    """Dual-dialect POS payment method ledger and cash drawer reconciliation manager."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS pos_payments ("
                    "payment_id TEXT PRIMARY KEY, "
                    "plate_text TEXT NOT NULL, "
                    "amount REAL NOT NULL, "
                    "method TEXT NOT NULL, "
                    "category TEXT NOT NULL, "
                    "operator_name TEXT NOT NULL, "
                    "reference TEXT NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS cash_reconciliations ("
                    "reconciliation_id TEXT PRIMARY KEY, "
                    "operator_name TEXT NOT NULL, "
                    "expected_cash REAL NOT NULL, "
                    "counted_cash REAL NOT NULL, "
                    "variance REAL NOT NULL, "
                    "note TEXT NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.commit()

    def record_payment(
        self,
        *,
        plate_text: str,
        amount: float,
        method: PaymentMethod,
        category: str = "parking",
        operator_name: str = "operator",
        reference: str = "",
    ) -> PosPaymentEntry:
        clean_plate = _normalize_plate(plate_text)
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must have at least 2 characters")
        if amount <= 0.0:
            raise InvalidInputError("amount must be > 0")
        rounded = round(float(amount), 2)
        clean_cat = category.strip().lower()[:40] or "parking"
        clean_op = operator_name.strip()[:60] or "operator"
        clean_ref = reference.strip()[:60]
        now_ms = int(time.time() * 1000)
        payment_id = f"pay-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO pos_payments "
                    "(payment_id, plate_text, amount, method, category, operator_name, "
                    "reference, created_epoch_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?);"
                ),
                (payment_id, clean_plate, rounded, method, clean_cat, clean_op, clean_ref, now_ms),
            )
            conn.commit()
        return PosPaymentEntry(
            payment_id=payment_id,
            plate_text=clean_plate,
            amount=rounded,
            method=method,
            category=clean_cat,
            operator_name=clean_op,
            reference=clean_ref,
            created_epoch_ms=now_ms,
        )

    def reconcile_cash(
        self,
        *,
        operator_name: str,
        counted_cash: float,
        note: str = "",
    ) -> CashReconciliationReport:
        if counted_cash < 0.0:
            raise InvalidInputError("counted_cash must be >= 0")
        clean_op = operator_name.strip()[:60] or "operator"
        clean_note = note.strip()[:240]
        now_ms = int(time.time() * 1000)
        rec_id = f"rec-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(amount), 0.0) FROM pos_payments WHERE method = 'cash';"
            ).fetchone()
            expected = round(float(row[0]) if row is not None else 0.0, 2)
            counted = round(float(counted_cash), 2)
            variance = round(counted - expected, 2)
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO cash_reconciliations "
                    "(reconciliation_id, operator_name, expected_cash, counted_cash, variance, "
                    "note, created_epoch_ms) VALUES (?, ?, ?, ?, ?, ?, ?);"
                ),
                (rec_id, clean_op, expected, counted, variance, clean_note, now_ms),
            )
            conn.commit()
        return CashReconciliationReport(
            reconciliation_id=rec_id,
            operator_name=clean_op,
            expected_cash=expected,
            counted_cash=counted,
            variance=variance,
            note=clean_note,
            created_epoch_ms=now_ms,
        )

    def summary(self, *, limit: int = 50) -> PosLedgerSummary:
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            prows = conn.execute(
                self.engine.adapt_sql(
                    "SELECT payment_id, plate_text, amount, method, category, operator_name, "
                    "reference, created_epoch_ms FROM pos_payments "
                    "ORDER BY created_epoch_ms DESC LIMIT ?;"
                ),
                (clamped,),
            ).fetchall()
            rrows = conn.execute(
                self.engine.adapt_sql(
                    "SELECT reconciliation_id, operator_name, expected_cash, counted_cash, "
                    "variance, note, created_epoch_ms FROM cash_reconciliations "
                    "ORDER BY created_epoch_ms DESC LIMIT ?;"
                ),
                (clamped,),
            ).fetchall()
            totals = conn.execute(
                "SELECT method, COALESCE(SUM(amount), 0.0), COUNT(*) "
                "FROM pos_payments GROUP BY method;"
            ).fetchall()
        by_method: dict[str, float] = {"cash": 0.0, "card": 0.0, "hgs": 0.0, "corporate": 0.0}
        count = 0
        for row in totals:
            key = str(row[0]).strip().lower()
            val = round(float(str(row[1])), 2)
            cnt = int(str(row[2]))
            count += cnt
            if key in by_method:
                by_method[key] = val
        payments = tuple(
            PosPaymentEntry(
                payment_id=str(r[0]),
                plate_text=str(r[1]),
                amount=float(str(r[2])),
                method=_as_method(str(r[3])),
                category=str(r[4]),
                operator_name=str(r[5]),
                reference=str(r[6]),
                created_epoch_ms=max(0, int(str(r[7]))),
            )
            for r in prows
        )
        recons = tuple(
            CashReconciliationReport(
                reconciliation_id=str(r[0]),
                operator_name=str(r[1]),
                expected_cash=float(str(r[2])),
                counted_cash=float(str(r[3])),
                variance=float(str(r[4])),
                note=str(r[5]),
                created_epoch_ms=max(0, int(str(r[6]))),
            )
            for r in rrows
        )
        total = round(sum(by_method.values()), 2)
        return PosLedgerSummary(
            total_collected=total,
            cash_total=by_method["cash"],
            card_total=by_method["card"],
            hgs_total=by_method["hgs"],
            corporate_total=by_method["corporate"],
            payment_count=count,
            payments=payments,
            reconciliations=recons,
        )


__all__ = [
    "CashReconciliationReport",
    "PaymentMethod",
    "PosLedgerManager",
    "PosLedgerSummary",
    "PosPaymentEntry",
]
