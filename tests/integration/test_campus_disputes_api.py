import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.disputes import FeeDisputeManager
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


def test_fee_disputes_postgres_and_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_dsp.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = FeeDisputeManager(engine)
    d1 = mgr.open_dispute(
        plate_text="34 dsp 1",
        reason="plate_misread",
        charged_amount=120.0,
        requested_refund=60.0,
    )
    with pytest.raises(InvalidInputError):
        mgr.open_dispute(
            plate_text="34DSP2",
            reason="tariff_error",
            charged_amount=50.0,
            requested_refund=80.0,
        )

    restarted = FeeDisputeManager(engine)
    approved = restarted.resolve_dispute(
        d1.dispute_id,
        status="approved_refund",
        approved_refund=50.0,
        reviewer="admin",
    )
    assert approved.approved_refund == 50.0
    d2 = restarted.open_dispute(
        plate_text="34DSP3",
        reason="barrier_delay",
        charged_amount=100.0,
        requested_refund=40.0,
    )
    rejected = restarted.resolve_dispute(d2.dispute_id, status="rejected", reviewer="admin")
    assert rejected.approved_refund == 0.0
    assert restarted.summary().total_refunded == 50.0
    with pytest.raises(InvalidInputError):
        restarted.resolve_dispute("dsp-missing", status="rejected")
    engine.close()


def test_fee_disputes_api_and_rbac(tmp_path: Path) -> None:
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

    created = client.post(
        "/v1/campus/disputes",
        headers=op_hdr,
        json={
            "plate_text": "06DSP1",
            "reason": "double_charge",
            "charged_amount": 100.0,
            "requested_refund": 50.0,
        },
    )
    assert created.status_code == 200
    did = created.json()["dispute_id"]

    assert (
        client.post(
            f"/v1/admin/campus/disputes/{did}/resolve",
            headers=op_hdr,
            json={"status": "approved_refund", "approved_refund": 50.0},
        ).status_code
        == 403
    )
    resolved = client.post(
        f"/v1/admin/campus/disputes/{did}/resolve",
        headers=admin_hdr,
        json={"status": "approved_refund", "approved_refund": 50.0},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "approved_refund"
    assert client.get("/v1/campus/disputes", headers=op_hdr).status_code == 200
