import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.deliveries import DeliveryFastPassManager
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


def test_delivery_passes_overstay_and_pg_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_dlv.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = DeliveryFastPassManager(engine)
    p1 = mgr.issue_pass(
        plate_text="34 crg 1",
        company_name="FastCargo",
        delivery_type="cargo",
        target_block="B Blok",
        allowed_minutes=15,
        now_epoch_ms=1_000_000,
    )
    assert p1.plate_text == "34CRG1"
    assert p1.status == "active"

    restarted = DeliveryFastPassManager(engine)
    overstay = restarted.summary(now_epoch_ms=1_000_000 + 25 * 60_000)
    assert overstay.overstay_count == 1
    assert overstay.passes[0].overstay_minutes == 10

    done = restarted.complete_pass(p1.pass_id, now_epoch_ms=1_000_000 + 26 * 60_000)
    assert done.status == "completed"
    with pytest.raises(InvalidInputError):
        restarted.complete_pass("dlv-missing")
    engine.close()


def test_delivery_passes_api(tmp_path: Path) -> None:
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
        "/v1/campus/deliveries",
        headers=op_hdr,
        json={
            "plate_text": "06KRY9",
            "company_name": "JetCourier",
            "delivery_type": "food_delivery",
            "target_block": "C Blok",
            "allowed_minutes": 15,
        },
    )
    assert created.status_code == 200
    pid = created.json()["pass_id"]
    assert client.get("/v1/campus/deliveries", headers=op_hdr).json()["active_count"] == 1
    done = client.post(f"/v1/campus/deliveries/{pid}/complete", headers=op_hdr)
    assert done.status_code == 200
    assert done.json()["status"] == "completed"
    assert client.post("/v1/campus/deliveries/dlv-none/complete", headers=op_hdr).status_code == 422
