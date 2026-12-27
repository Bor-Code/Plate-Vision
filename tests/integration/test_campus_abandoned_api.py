import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.abandoned import AbandonedVehicleTracker
from plate_vision.serving.app import AsgiTestClient, create_app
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


def test_abandoned_vehicle_postgres_workflow_and_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_abd.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = AbandonedVehicleTracker(engine)
    c1 = mgr.flag_vehicle(plate_text="34 abd 1", location_slot="b04", days_parked=21, notes="dusty")
    assert c1.plate_text == "34ABD1"
    assert c1.location_slot == "B04"

    restarted = AbandonedVehicleTracker(engine)
    assert restarted.advance_case(c1.case_id, stage="notice_placed").stage == "notice_placed"
    assert restarted.advance_case(c1.case_id, stage="police_notified").stage == "police_notified"
    assert restarted.advance_case(c1.case_id, stage="towed").stage == "towed"
    assert restarted.summary(stage="towed").towed_count == 1
    c2 = restarted.flag_vehicle(plate_text="06ABD2", location_slot="A09", days_parked=10)
    assert restarted.advance_case(c2.case_id, stage="owner_claimed").stage == "owner_claimed"
    with pytest.raises(InvalidInputError):
        restarted.advance_case("abd-missing", stage="towed")
    engine.close()


def test_abandoned_vehicle_api(tmp_path: Path) -> None:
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
        "/v1/campus/abandoned",
        headers=op_hdr,
        json={"plate_text": "35ABD9", "location_slot": "K2-B08", "days_parked": 30},
    )
    assert created.status_code == 200
    cid = created.json()["case_id"]
    upd = client.post(
        f"/v1/campus/abandoned/{cid}/stage",
        headers=op_hdr,
        json={"stage": "notice_placed", "notes": "windshield notice"},
    )
    assert upd.status_code == 200
    assert client.get("/v1/campus/abandoned?stage=notice_placed", headers=op_hdr).status_code == 200
    assert (
        client.post(
            "/v1/campus/abandoned/abd-none/stage",
            headers=op_hdr,
            json={"stage": "towed"},
        ).status_code
        == 422
    )
