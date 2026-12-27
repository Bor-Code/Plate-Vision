import sqlite3
from pathlib import Path
from typing import Any

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.pos_ledger import PosLedgerManager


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


def test_pos_ledger_postgres_reconciliation_and_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_pos.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = PosLedgerManager(engine)
    mgr.record_payment(plate_text="34PAY1", amount=100.0, method="cash")
    mgr.record_payment(plate_text="34PAY2", amount=50.0, method="cash")
    mgr.record_payment(plate_text="34PAY3", amount=200.0, method="card")
    mgr.record_payment(plate_text="34PAY4", amount=80.0, method="hgs")
    mgr.record_payment(plate_text="34PAY5", amount=500.0, method="corporate")

    restarted = PosLedgerManager(engine)
    summary = restarted.summary()
    assert summary.cash_total == 150.0
    assert summary.card_total == 200.0
    assert summary.hgs_total == 80.0
    assert summary.corporate_total == 500.0
    assert summary.total_collected == 930.0
    assert summary.payment_count == 5

    short = restarted.reconcile_cash(operator_name="op1", counted_cash=140.0, note="short 10")
    assert short.variance == -10.0
    exact = restarted.reconcile_cash(operator_name="op1", counted_cash=150.0, note="ok")
    assert exact.variance == 0.0
    over = restarted.reconcile_cash(operator_name="op1", counted_cash=175.0, note="over 25")
    assert over.variance == 25.0
    assert len(restarted.summary().reconciliations) == 3
    engine.close()


def test_pos_ledger_api_endpoints(tmp_path: Path) -> None:
    cfg = ServingConfig(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
        domain_sqlite_path=tmp_path / "domain.db",
    )
    client = AsgiTestClient(create_app(config=cfg))
    op_hdr = _login_headers(client, "operator", "operator-password")

    p1 = client.post(
        "/v1/commerce/pos/payments",
        headers=op_hdr,
        json={"plate_text": "06POS1", "amount": 120.0, "method": "cash"},
    )
    assert p1.status_code == 200
    rec = client.post(
        "/v1/commerce/pos/reconcile",
        headers=op_hdr,
        json={"operator_name": "operator", "counted_cash": 120.0, "note": "exact"},
    )
    assert rec.status_code == 200
    assert rec.json()["variance"] == 0.0
    summary = client.get("/v1/commerce/pos/summary", headers=op_hdr)
    assert summary.status_code == 200
    assert summary.json()["total_collected"] == 120.0
