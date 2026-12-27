import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.car_wash import CarWashManager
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


def test_car_wash_postgres_workflow_and_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_wash.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = CarWashManager(engine)
    order = mgr.create_order("34 wsh 11", "interior_exterior", notes="SUV")
    assert order.plate_text == "34WSH11"
    assert order.price == 350.0
    assert mgr.plate_pending_total("34WSH11") == 350.0

    restarted = CarWashManager(engine)
    assert restarted.advance_status(order.order_id, "washing").status == "washing"
    assert restarted.advance_status(order.order_id, "drying").status == "drying"
    assert restarted.advance_status(order.order_id, "ready").status == "ready"
    assert len(restarted.summary(status="ready").orders) == 1
    assert restarted.advance_status(order.order_id, "delivered").status == "delivered"
    assert restarted.summary().total_revenue == 350.0
    assert restarted.plate_pending_total("34WSH11") == 0.0

    with pytest.raises(InvalidInputError):
        restarted.advance_status("wsh-missing", "ready")
    assert restarted.create_order("06A1", "detailing_vip").package_code == "detailing_vip"
    assert restarted.create_order("06A2", "tire_care").package_code == "tire_care"
    engine.close()


def test_car_wash_api_endpoints(tmp_path: Path) -> None:
    cfg = ServingConfig(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
        domain_sqlite_path=tmp_path / "domain.db",
    )
    client = AsgiTestClient(create_app(config=cfg))
    op_hdr = _login_headers(client, "operator", "operator-password")

    created = client.post(
        "/v1/facility/wash/orders",
        headers=op_hdr,
        json={"plate_text": "35WSH99", "package_code": "exterior", "notes": "fast"},
    )
    assert created.status_code == 200
    oid = created.json()["order_id"]

    upd = client.post(
        f"/v1/facility/wash/orders/{oid}/status",
        headers=op_hdr,
        json={"status": "washing"},
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "washing"

    lst = client.get("/v1/facility/wash/orders?status=washing", headers=op_hdr)
    assert lst.status_code == 200
    assert len(lst.json()["orders"]) == 1
    assert (
        client.post(
            "/v1/facility/wash/orders/wsh-nope/status",
            headers=op_hdr,
            json={"status": "ready"},
        ).status_code
        == 422
    )
