import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.bay_sharing import SharedBayScheduler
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


def test_bay_sharing_overlap_and_pg_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_bay.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = SharedBayScheduler(engine)
    day = mgr.create_allocation(
        slot_id="a01",
        plate_text="34 day 1",
        role="office_day",
        start_hour=8,
        end_hour=18,
    )
    night = mgr.create_allocation(
        slot_id="A01",
        plate_text="34 ngt 1",
        role="resident_night",
        start_hour=18,
        end_hour=24,
    )
    assert day.slot_id == "A01"
    assert night.role == "resident_night"

    with pytest.raises(InvalidInputError):
        mgr.create_allocation(
            slot_id="A01",
            plate_text="34CNF1",
            role="visitor_flex",
            start_hour=12,
            end_hour=20,
        )
    with pytest.raises(InvalidInputError):
        mgr.create_allocation(
            slot_id="A02",
            plate_text="34BAD1",
            role="visitor_flex",
            start_hour=18,
            end_hour=8,
        )

    restarted = SharedBayScheduler(engine)
    assert restarted.summary(slot_id="A01").total_allocations == 2
    assert restarted.delete_allocation(night.allocation_id) is True
    with pytest.raises(InvalidInputError):
        restarted.delete_allocation("bay-missing")
    engine.close()


def test_bay_sharing_api_endpoints(tmp_path: Path) -> None:
    cfg = ServingConfig(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
        domain_sqlite_path=tmp_path / "domain.db",
    )
    client = AsgiTestClient(create_app(config=cfg))
    op_hdr = _login_headers(client, "operator", "operator-password")

    r1 = client.post(
        "/v1/campus/bay-sharing",
        headers=op_hdr,
        json={"slot_id": "B01", "plate_text": "06BAY1", "start_hour": 8, "end_hour": 16},
    )
    assert r1.status_code == 200
    aid = r1.json()["allocation_id"]
    r_conflict = client.post(
        "/v1/campus/bay-sharing",
        headers=op_hdr,
        json={"slot_id": "B01", "plate_text": "06BAY2", "start_hour": 14, "end_hour": 20},
    )
    assert r_conflict.status_code == 422
    assert client.get("/v1/campus/bay-sharing?slot_id=B01", headers=op_hdr).status_code == 200
    assert (
        client.request("DELETE", f"/v1/campus/bay-sharing/{aid}", headers=op_hdr).status_code == 200
    )
