import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.assets import AssetMaintenanceManager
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


def test_asset_maintenance_postgres_mttr_and_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_mnt.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = AssetMaintenanceManager(engine)
    t1 = mgr.create_ticket(
        asset_code="bar-01",
        asset_type="barrier",
        title="Arm jammed",
        priority="critical",
        next_pm_date="2027-01-15",
        created_epoch_ms=1_000_000,
    )
    assert t1.asset_code == "BAR-01"

    restarted = AssetMaintenanceManager(engine)
    assert restarted.update_ticket(t1.ticket_id, status="assigned", technician="ali").status == (
        "assigned"
    )
    assert restarted.update_ticket(t1.ticket_id, status="waiting_parts").status == "waiting_parts"
    resolved = restarted.update_ticket(
        t1.ticket_id,
        status="resolved",
        now_epoch_ms=1_000_000 + 30 * 60_000,
    )
    assert resolved.status == "resolved"
    summary = restarted.summary()
    assert summary.resolved_count == 1
    assert summary.avg_mttr_minutes == 30.0
    assert len(restarted.summary(status="resolved").tickets) == 1
    with pytest.raises(InvalidInputError):
        restarted.update_ticket("mnt-missing", status="resolved")
    engine.close()


def test_asset_maintenance_api_endpoints(tmp_path: Path) -> None:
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
        "/v1/commerce/assets/tickets",
        headers=op_hdr,
        json={"asset_code": "CAM-02", "asset_type": "anpr_camera", "title": "Lens blur"},
    )
    assert created.status_code == 200
    tid = created.json()["ticket_id"]

    upd = client.post(
        f"/v1/commerce/assets/tickets/{tid}/status",
        headers=op_hdr,
        json={"status": "resolved", "technician": "tech1"},
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "resolved"
    lst = client.get("/v1/commerce/assets/tickets?status=resolved", headers=op_hdr)
    assert lst.status_code == 200
    assert len(lst.json()["tickets"]) == 1
    assert (
        client.post(
            "/v1/commerce/assets/tickets/mnt-none/status",
            headers=op_hdr,
            json={"status": "resolved"},
        ).status_code
        == 422
    )
