import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.slot_map import ParkingSlotMapManager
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


def test_slot_map_postgres_persistence_and_rules(tmp_path: Path) -> None:
    backing = tmp_path / "pg_slots.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = ParkingSlotMapManager(engine)
    summary = mgr.list_slots()
    assert summary.total_slots == 24
    assert summary.available_count == 24
    assert summary.floors == ("K1", "K2")

    assigned = mgr.assign_slot("a01", "34 abc 123")
    assert assigned.status == "occupied"
    assert assigned.plate_text == "34ABC123"

    with pytest.raises(InvalidInputError):
        mgr.assign_slot("A02", "34ABC123")

    mgr.set_slot_status("B09", "maintenance")
    with pytest.raises(InvalidInputError):
        mgr.assign_slot("B09", "06EV01")

    restarted = ParkingSlotMapManager(engine)
    found = restarted.find_plate("ABC123")
    assert [s.slot_id for s in found] == ["A01"]
    assert restarted.find_plate("") == ()
    assert len(restarted.list_slots(floor="K2").slots) == 12
    assert restarted.set_slot_status("A05", "reserved", plate_text="06RES01").status == "reserved"
    ev_slot = restarted.set_slot_status("B10", "ev_charging", plate_text="34EV10")
    assert ev_slot.status == "ev_charging"
    with pytest.raises(InvalidInputError):
        restarted.assign_slot("Z99", "34BAD99")
    assert restarted.release_slot("A01").status == "available"
    engine.close()


def test_slot_map_api_endpoints_and_rbac(tmp_path: Path) -> None:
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

    r_list = client.get("/v1/facility/slots?floor=K1", headers=op_hdr)
    assert r_list.status_code == 200
    assert len(r_list.json()["slots"]) == 12

    r_assign = client.post(
        "/v1/facility/slots/A03/assign",
        headers=op_hdr,
        json={"plate_text": "35IZM35", "status": "occupied"},
    )
    assert r_assign.status_code == 200
    assert r_assign.json()["plate_text"] == "35IZM35"

    r_find = client.get("/v1/facility/slots/find?plate=IZM", headers=op_hdr)
    assert r_find.status_code == 200
    assert r_find.json()["count"] == 1

    r_op_maint = client.post(
        "/v1/admin/facility/slots/A04/status",
        headers=op_hdr,
        json={"status": "maintenance"},
    )
    assert r_op_maint.status_code == 403

    r_adm_maint = client.post(
        "/v1/admin/facility/slots/A04/status",
        headers=admin_hdr,
        json={"status": "maintenance"},
    )
    assert r_adm_maint.status_code == 200
    assert r_adm_maint.json()["status"] == "maintenance"

    r_rel = client.post("/v1/facility/slots/A03/release", headers=op_hdr)
    assert r_rel.status_code == 200
    assert r_rel.json()["status"] == "available"
