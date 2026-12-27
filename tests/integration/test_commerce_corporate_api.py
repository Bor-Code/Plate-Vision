import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.corporate import CorporateAccountManager
from plate_vision.utils.exceptions import InvalidInputError


class _StrictPgCursor:
    def __init__(self, cur: sqlite3.Cursor) -> None:
        self._cur = cur

    def execute(self, sql: str, params: Any = ()) -> "_StrictPgCursor":
        assert "?" not in sql
        assert "AUTOINCREMENT" not in sql
        if "CREATE TABLE" in sql.upper():
            assert " INTEGER " not in sql
        translated = sql.replace("BIGSERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
        translated = translated.replace(" DOUBLE PRECISION ", " REAL ").replace("%s", "?")
        self._cur.execute(translated, tuple(params))
        return self

    def fetchone(self) -> Any:
        return self._cur.fetchone()

    def fetchall(self) -> Any:
        return self._cur.fetchall()


class _StrictPgConnection:
    def __init__(self, path: Path) -> None:
        self._conn = sqlite3.connect(path, check_same_thread=False)

    def cursor(self) -> _StrictPgCursor:
        return _StrictPgCursor(self._conn.cursor())

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


def _login_headers(client: AsgiTestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_corporate_postgres_quota_invoicing_and_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_corp.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = CorporateAccountManager(engine)
    acct = mgr.create_account(
        company_name="Acme Plaza",
        tax_id="1234567890",
        vehicle_quota=2,
        monthly_rate_per_vehicle=1200.0,
    )
    acct = mgr.add_plate(acct.account_id, "34 acm 1")
    acct = mgr.add_plate(acct.account_id, "34 acm 2")
    assert len(acct.plates) == 2
    with pytest.raises(InvalidInputError):
        mgr.add_plate(acct.account_id, "34ACM3")

    restarted = CorporateAccountManager(engine)
    inv = restarted.generate_invoice(acct.account_id, "2026-12")
    assert inv.vehicle_count == 2
    assert inv.total_amount == 2400.0
    assert restarted.update_invoice_status(inv.invoice_id, "paid").status == "paid"
    assert restarted.remove_plate(acct.account_id, "34ACM2").plates == ("34ACM1",)
    assert restarted.summary().total_paid_amount == 2400.0
    with pytest.raises(InvalidInputError):
        restarted.update_invoice_status("inv-missing", "paid")
    engine.close()


def test_corporate_api_and_rbac(tmp_path: Path) -> None:
    cfg = ServingConfig(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
        domain_sqlite_path=tmp_path / "domain.db",
    )
    client = AsgiTestClient(create_app(config=cfg))
    admin_hdr = _login_headers(client, "admin", "admin-password")
    op_hdr = _login_headers(client, "operator", "operator-password")

    assert (
        client.post(
            "/v1/admin/commerce/corporate/accounts",
            headers=op_hdr,
            json={"company_name": "Blocked Corp"},
        ).status_code
        == 403
    )
    acct = client.post(
        "/v1/admin/commerce/corporate/accounts",
        headers=admin_hdr,
        json={"company_name": "Beta A.S.", "vehicle_quota": 5, "monthly_rate_per_vehicle": 1000.0},
    )
    assert acct.status_code == 200
    aid = acct.json()["account_id"]
    client.post(
        f"/v1/admin/commerce/corporate/accounts/{aid}/plates",
        headers=admin_hdr,
        json={"plate_text": "06BET01"},
    )
    inv = client.post(
        "/v1/admin/commerce/corporate/invoices",
        headers=admin_hdr,
        json={"account_id": aid, "billing_period": "2026-12"},
    )
    assert inv.status_code == 200
    iid = inv.json()["invoice_id"]
    paid = client.post(
        f"/v1/admin/commerce/corporate/invoices/{iid}/status",
        headers=admin_hdr,
        json={"status": "paid"},
    )
    assert paid.status_code == 200
    assert client.get("/v1/commerce/corporate", headers=op_hdr).status_code == 200
