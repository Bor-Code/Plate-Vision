import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.environment import GarageEnvironmentMonitor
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


def test_environment_auto_ventilation_and_pg_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_env.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = GarageEnvironmentMonitor(engine)
    assert len(mgr.summary().floors) == 3

    assert (
        mgr.record_reading(
            floor="K1", co_ppm=10.0, temperature_c=20.0, humidity_pct=40.0
        ).fan_mode_applied
        == "eco"
    )
    assert (
        mgr.record_reading(
            floor="K1", co_ppm=35.0, temperature_c=22.0, humidity_pct=45.0
        ).fan_mode_applied
        == "normal"
    )
    assert (
        mgr.record_reading(
            floor="K2", co_ppm=65.0, temperature_c=25.0, humidity_pct=50.0
        ).fan_mode_applied
        == "turbo"
    )
    haz = mgr.record_reading(floor="B1", co_ppm=120.0, temperature_c=27.0, humidity_pct=55.0)
    assert haz.quality_level == "hazardous"
    assert haz.fan_mode_applied == "emergency_purge"

    restarted = GarageEnvironmentMonitor(engine)
    assert restarted.summary().warning_floors_count == 2
    over = restarted.set_ventilation_mode("B1", mode="turbo", lighting_pct=80)
    assert over.fan_mode == "turbo"
    assert over.lighting_pct == 80
    with pytest.raises(InvalidInputError):
        restarted.set_ventilation_mode("Z9", mode="eco")
    engine.close()


def test_environment_api_and_rbac(tmp_path: Path) -> None:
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

    rec = client.post(
        "/v1/campus/environment/readings",
        headers=op_hdr,
        json={"floor": "B1", "co_ppm": 70.0, "temperature_c": 24.0, "humidity_pct": 50.0},
    )
    assert rec.status_code == 200
    assert rec.json()["fan_mode_applied"] == "turbo"

    assert (
        client.post(
            "/v1/admin/campus/environment/B1/ventilation",
            headers=op_hdr,
            json={"mode": "eco"},
        ).status_code
        == 403
    )
    adm = client.post(
        "/v1/admin/campus/environment/B1/ventilation",
        headers=admin_hdr,
        json={"mode": "eco", "lighting_pct": 60},
    )
    assert adm.status_code == 200
    assert adm.json()["fan_mode"] == "eco"
    assert client.get("/v1/campus/environment", headers=op_hdr).status_code == 200
