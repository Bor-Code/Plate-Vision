import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.ev_charging import EvChargingManager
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


def test_ev_charging_postgres_billing_and_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_ev.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = EvChargingManager(engine)
    assert mgr.summary().total_chargers == 4

    sess = mgr.start_session("EV-03", "34 ev 100")
    with pytest.raises(InvalidInputError):
        mgr.start_session("EV-03", "06OTHER")

    restarted = EvChargingManager(engine)
    stopped = restarted.stop_session(sess.session_id, kwh_delivered=20.0, idle_minutes=5.0)
    assert stopped.energy_cost == 220.0
    assert stopped.idle_cost == 10.0
    assert stopped.total_cost == 230.0
    with pytest.raises(InvalidInputError):
        restarted.stop_session(sess.session_id, kwh_delivered=1.0)

    bay = restarted.update_charger("EV-01", status="fault", rate_per_kwh=9.5, idle_fee_per_min=3.0)
    assert bay.status == "fault"
    assert bay.rate_per_kwh == 9.5
    assert restarted.summary().total_revenue == 230.0
    engine.close()


def test_ev_charging_api_and_rbac(tmp_path: Path) -> None:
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

    start = client.post(
        "/v1/facility/ev/sessions/start",
        headers=op_hdr,
        json={"charger_id": "EV-01", "plate_text": "34EV202"},
    )
    assert start.status_code == 200
    sid = start.json()["session_id"]

    stop = client.post(
        f"/v1/facility/ev/sessions/{sid}/stop",
        headers=op_hdr,
        json={"kwh_delivered": 10.0, "idle_minutes": 2.0},
    )
    assert stop.status_code == 200
    assert stop.json()["total_cost"] == 89.0

    assert (
        client.post(
            "/v1/admin/facility/ev/chargers/EV-02",
            headers=op_hdr,
            json={"status": "fault"},
        ).status_code
        == 403
    )
    adm = client.post(
        "/v1/admin/facility/ev/chargers/EV-02",
        headers=admin_hdr,
        json={"status": "fault", "rate_per_kwh": 10.0},
    )
    assert adm.status_code == 200
    assert adm.json()["status"] == "fault"
    assert client.get("/v1/facility/ev/status", headers=op_hdr).status_code == 200
