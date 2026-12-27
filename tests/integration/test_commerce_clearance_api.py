import sqlite3
from pathlib import Path
from typing import Any

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.clearance import VehicleClearanceGuard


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


def test_clearance_guard_postgres_rules_and_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_clr.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = VehicleClearanceGuard(engine)
    assert (
        mgr.evaluate_entry(plate_text="34OK1", vehicle_class="sedan", height_cm=155).action
        == "allow_indoor"
    )
    assert (
        mgr.evaluate_entry(
            plate_text="34LPG1", vehicle_class="sedan", height_cm=155, has_lpg=True
        ).action
        == "redirect_outdoor"
    )
    assert (
        mgr.evaluate_entry(plate_text="34VAN1", vehicle_class="van", height_cm=240).action
        == "redirect_outdoor"
    )
    assert (
        mgr.evaluate_entry(plate_text="34TRK1", vehicle_class="truck", height_cm=200).action
        == "redirect_outdoor"
    )
    assert (
        mgr.evaluate_entry(plate_text="34BIG1", vehicle_class="truck", height_cm=340).action
        == "deny"
    )

    mgr.update_policy(
        max_height_cm=250,
        block_lpg_indoor=False,
        block_trucks_indoor=False,
        outdoor_zone_label="North Lot",
    )
    restarted = VehicleClearanceGuard(engine)
    assert restarted.get_policy().max_height_cm == 250
    assert (
        restarted.evaluate_entry(
            plate_text="34LPG2", vehicle_class="lpg_vehicle", height_cm=170
        ).action
        == "allow_indoor"
    )
    assert restarted.summary().total_checks == 6
    engine.close()


def test_clearance_api_and_rbac(tmp_path: Path) -> None:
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

    ev = client.post(
        "/v1/commerce/clearance/evaluate",
        headers=op_hdr,
        json={"plate_text": "06CLR1", "vehicle_class": "suv", "height_cm": 180, "has_lpg": True},
    )
    assert ev.status_code == 200
    assert ev.json()["action"] == "redirect_outdoor"

    assert (
        client.post(
            "/v1/admin/commerce/clearance/policy",
            headers=op_hdr,
            json={"max_height_cm": 230},
        ).status_code
        == 403
    )
    pol = client.post(
        "/v1/admin/commerce/clearance/policy",
        headers=admin_hdr,
        json={"max_height_cm": 230, "block_lpg_indoor": True, "block_trucks_indoor": True},
    )
    assert pol.status_code == 200
    assert pol.json()["max_height_cm"] == 230
    assert client.get("/v1/commerce/clearance/summary", headers=op_hdr).status_code == 200
