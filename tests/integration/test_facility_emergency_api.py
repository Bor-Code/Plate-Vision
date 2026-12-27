import sqlite3
from pathlib import Path
from typing import Any

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.emergency import EmergencyEvacuationManager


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


def test_emergency_postgres_persistence_and_history(tmp_path: Path) -> None:
    backing = tmp_path / "pg_emg.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = EmergencyEvacuationManager(engine)
    assert mgr.is_active is False

    activated = mgr.activate(reason="earthquake", triggered_by="chief", note="Zone A alert")
    assert activated.active is True
    assert activated.barriers_locked_open is True
    assert activated.fee_waived is True

    restarted = EmergencyEvacuationManager(engine)
    assert restarted.is_active is True
    assert restarted.status().reason == "earthquake"

    deactivated = restarted.deactivate(triggered_by="chief", note="All clear")
    assert deactivated.active is False
    assert len(deactivated.history) == 2
    assert deactivated.history[0].action == "deactivate"
    assert deactivated.history[1].action == "activate"
    engine.close()


def test_emergency_api_gate_sync_and_rbac(tmp_path: Path) -> None:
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
            "/v1/admin/facility/emergency/activate",
            headers=op_hdr,
            json={"reason": "fire"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/v1/admin/facility/emergency/deactivate",
            headers=op_hdr,
            json={},
        ).status_code
        == 403
    )

    act = client.post(
        "/v1/admin/facility/emergency/activate",
        headers=admin_hdr,
        json={"reason": "fire", "triggered_by": "admin", "note": "floor 1"},
    )
    assert act.status_code == 200
    assert act.json()["active"] is True

    stat = client.get("/v1/facility/emergency/status", headers=op_hdr)
    assert stat.status_code == 200
    assert stat.json()["barriers_locked_open"] is True

    gate = client.get("/v1/gate/hardware/status", headers=op_hdr)
    assert gate.status_code == 200
    assert gate.json()["led"]["barrier_open"] is True

    deact = client.post(
        "/v1/admin/facility/emergency/deactivate",
        headers=admin_hdr,
        json={"triggered_by": "admin", "note": "resolved"},
    )
    assert deact.status_code == 200
    assert deact.json()["active"] is False
