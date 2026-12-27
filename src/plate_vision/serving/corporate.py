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

InvoiceStatus = Literal["draft", "issued", "paid", "overdue"]


class CorporateAccount(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    account_id: str
    company_name: str
    tax_id: str
    vehicle_quota: int = Field(ge=1)
    monthly_rate_per_vehicle: float = Field(gt=0.0)
    plates: tuple[str, ...]
    active: bool
    created_epoch_ms: int = Field(ge=0)


class CorporateInvoice(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    invoice_id: str
    account_id: str
    company_name: str
    billing_period: str
    vehicle_count: int = Field(ge=1)
    total_amount: float = Field(ge=0.0)
    status: InvoiceStatus
    created_epoch_ms: int = Field(ge=0)


class CorporateBillingSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_accounts: int = Field(ge=0)
    total_linked_plates: int = Field(ge=0)
    total_invoiced_amount: float = Field(ge=0.0)
    total_paid_amount: float = Field(ge=0.0)
    accounts: tuple[CorporateAccount, ...]
    invoices: tuple[CorporateInvoice, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_invoice_status(raw: str) -> InvoiceStatus:
    val = raw.strip().lower()
    if val == "issued":
        return "issued"
    if val == "paid":
        return "paid"
    if val == "overdue":
        return "overdue"
    return "draft"


class CorporateAccountManager:
    """Dual-dialect corporate fleet accounts and monthly invoicing manager."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS corporate_accounts ("
                    "account_id TEXT PRIMARY KEY, "
                    "company_name TEXT NOT NULL, "
                    "tax_id TEXT NOT NULL, "
                    "vehicle_quota INTEGER NOT NULL, "
                    "monthly_rate_per_vehicle REAL NOT NULL, "
                    "plates_json TEXT NOT NULL, "
                    "active INTEGER NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS corporate_invoices ("
                    "invoice_id TEXT PRIMARY KEY, "
                    "account_id TEXT NOT NULL, "
                    "company_name TEXT NOT NULL, "
                    "billing_period TEXT NOT NULL, "
                    "vehicle_count INTEGER NOT NULL, "
                    "total_amount REAL NOT NULL, "
                    "status TEXT NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.commit()

    @staticmethod
    def _row_to_account(row: tuple[object, ...]) -> CorporateAccount:
        plates_raw = json.loads(str(row[5])) if row[5] else []
        plates = tuple(str(p) for p in plates_raw) if isinstance(plates_raw, list) else ()
        return CorporateAccount(
            account_id=str(row[0]),
            company_name=str(row[1]),
            tax_id=str(row[2]),
            vehicle_quota=max(1, int(str(row[3]))),
            monthly_rate_per_vehicle=float(str(row[4])),
            plates=plates,
            active=bool(int(str(row[6]))),
            created_epoch_ms=max(0, int(str(row[7]))),
        )

    @staticmethod
    def _row_to_invoice(row: tuple[object, ...]) -> CorporateInvoice:
        return CorporateInvoice(
            invoice_id=str(row[0]),
            account_id=str(row[1]),
            company_name=str(row[2]),
            billing_period=str(row[3]),
            vehicle_count=max(1, int(str(row[4]))),
            total_amount=float(str(row[5])),
            status=_as_invoice_status(str(row[6])),
            created_epoch_ms=max(0, int(str(row[7]))),
        )

    def _fetch_account_unlocked(self, conn: object, account_id: str) -> CorporateAccount:
        exec_fn = conn.execute  # type: ignore[attr-defined]
        row = exec_fn(
            self.engine.adapt_sql(
                "SELECT account_id, company_name, tax_id, vehicle_quota, "
                "monthly_rate_per_vehicle, plates_json, active, created_epoch_ms "
                "FROM corporate_accounts WHERE account_id = ?;"
            ),
            (account_id.strip(),),
        ).fetchone()
        if row is None:
            raise InvalidInputError(f"Unknown corporate account: {account_id}")
        return self._row_to_account(tuple(row))

    def create_account(
        self,
        *,
        company_name: str,
        tax_id: str = "",
        vehicle_quota: int = 10,
        monthly_rate_per_vehicle: float = 1500.0,
    ) -> CorporateAccount:
        clean_name = company_name.strip()
        if not clean_name:
            raise InvalidInputError("company_name must not be empty")
        if vehicle_quota < 1 or monthly_rate_per_vehicle <= 0.0:
            raise InvalidInputError("vehicle_quota >= 1 and rate > 0 required")
        account_id = f"crp-{uuid.uuid4().hex[:8]}"
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO corporate_accounts "
                    "(account_id, company_name, tax_id, vehicle_quota, monthly_rate_per_vehicle, "
                    "plates_json, active, created_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?, '[]', 1, ?);"
                ),
                (
                    account_id,
                    clean_name,
                    tax_id.strip(),
                    vehicle_quota,
                    monthly_rate_per_vehicle,
                    now_ms,
                ),
            )
            conn.commit()
        return CorporateAccount(
            account_id=account_id,
            company_name=clean_name,
            tax_id=tax_id.strip(),
            vehicle_quota=vehicle_quota,
            monthly_rate_per_vehicle=monthly_rate_per_vehicle,
            plates=(),
            active=True,
            created_epoch_ms=now_ms,
        )

    def add_plate(self, account_id: str, plate_text: str) -> CorporateAccount:
        clean_plate = _normalize_plate(plate_text)
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must have at least 2 characters")
        with self._lock, self.engine.connection() as conn:
            acct = self._fetch_account_unlocked(conn, account_id)
            if clean_plate in acct.plates:
                return acct
            if len(acct.plates) >= acct.vehicle_quota:
                raise InvalidInputError(
                    f"Account {acct.account_id} reached vehicle quota ({acct.vehicle_quota})"
                )
            updated_plates = sorted((*acct.plates, clean_plate))
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE corporate_accounts SET plates_json = ? WHERE account_id = ?;"
                ),
                (json.dumps(updated_plates), acct.account_id),
            )
            conn.commit()
            return self._fetch_account_unlocked(conn, acct.account_id)

    def remove_plate(self, account_id: str, plate_text: str) -> CorporateAccount:
        clean_plate = _normalize_plate(plate_text)
        with self._lock, self.engine.connection() as conn:
            acct = self._fetch_account_unlocked(conn, account_id)
            updated_plates = [p for p in acct.plates if p != clean_plate]
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE corporate_accounts SET plates_json = ? WHERE account_id = ?;"
                ),
                (json.dumps(updated_plates), acct.account_id),
            )
            conn.commit()
            return self._fetch_account_unlocked(conn, acct.account_id)

    def generate_invoice(self, account_id: str, billing_period: str) -> CorporateInvoice:
        clean_period = billing_period.strip()[:20]
        if not clean_period:
            raise InvalidInputError("billing_period must not be empty")
        invoice_id = f"inv-{uuid.uuid4().hex[:10]}"
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            acct = self._fetch_account_unlocked(conn, account_id)
            vehicle_count = max(1, len(acct.plates))
            total_amount = round(vehicle_count * acct.monthly_rate_per_vehicle, 2)
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO corporate_invoices "
                    "(invoice_id, account_id, company_name, billing_period, vehicle_count, "
                    "total_amount, status, created_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?, ?, 'issued', ?);"
                ),
                (
                    invoice_id,
                    acct.account_id,
                    acct.company_name,
                    clean_period,
                    vehicle_count,
                    total_amount,
                    now_ms,
                ),
            )
            conn.commit()
        return CorporateInvoice(
            invoice_id=invoice_id,
            account_id=acct.account_id,
            company_name=acct.company_name,
            billing_period=clean_period,
            vehicle_count=vehicle_count,
            total_amount=total_amount,
            status="issued",
            created_epoch_ms=now_ms,
        )

    def update_invoice_status(self, invoice_id: str, status: InvoiceStatus) -> CorporateInvoice:
        clean_id = invoice_id.strip()
        with self._lock, self.engine.connection() as conn:
            exists = conn.execute(
                self.engine.adapt_sql(
                    "SELECT invoice_id FROM corporate_invoices WHERE invoice_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
            if exists is None:
                raise InvalidInputError(f"Unknown corporate invoice: {clean_id}")
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE corporate_invoices SET status = ? WHERE invoice_id = ?;"
                ),
                (status, clean_id),
            )
            conn.commit()
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT invoice_id, account_id, company_name, billing_period, vehicle_count, "
                    "total_amount, status, created_epoch_ms "
                    "FROM corporate_invoices WHERE invoice_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
        assert row is not None
        return self._row_to_invoice(tuple(row))

    def summary(self, *, limit: int = 50) -> CorporateBillingSummary:
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            arows = conn.execute(
                "SELECT account_id, company_name, tax_id, vehicle_quota, "
                "monthly_rate_per_vehicle, plates_json, active, created_epoch_ms "
                "FROM corporate_accounts ORDER BY created_epoch_ms DESC;"
            ).fetchall()
            irows = conn.execute(
                self.engine.adapt_sql(
                    "SELECT invoice_id, account_id, company_name, billing_period, vehicle_count, "
                    "total_amount, status, created_epoch_ms "
                    "FROM corporate_invoices ORDER BY created_epoch_ms DESC LIMIT ?;"
                ),
                (clamped,),
            ).fetchall()
        accounts = tuple(self._row_to_account(tuple(r)) for r in arows)
        invoices = tuple(self._row_to_invoice(tuple(r)) for r in irows)
        return CorporateBillingSummary(
            total_accounts=len(accounts),
            total_linked_plates=sum(len(a.plates) for a in accounts),
            total_invoiced_amount=round(sum(i.total_amount for i in invoices), 2),
            total_paid_amount=round(sum(i.total_amount for i in invoices if i.status == "paid"), 2),
            accounts=accounts,
            invoices=invoices,
        )


__all__ = [
    "CorporateAccount",
    "CorporateAccountManager",
    "CorporateBillingSummary",
    "CorporateInvoice",
    "InvoiceStatus",
]
