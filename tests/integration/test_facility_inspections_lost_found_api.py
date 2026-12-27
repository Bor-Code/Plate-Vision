import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.inspections import InspectionAndLostFoundManager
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


def test_inspections_and_lost_found_postgres_persistence(tmp_path: Path) -> None:
    backing = tmp_path / "pg_insp.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = InspectionAndLostFoundManager(engine)
    ins = mgr.record_inspection(
        plate_text="34 dmg 77",
        inspector="valet1",
        damaged_zones=("front_bumper", "left_side", "front_bumper"),
        severity="dent",
        notes="Pre-existing scratch",
    )
    assert ins.plate_text == "34DMG77"
    assert ins.damaged_zones == ("front_bumper", "left_side")

    item = mgr.report_lost_item(
        title="Black Wallet",
        category="wallet",
        location_found="K1-A04",
        plate_text="34 dmg 77",
    )
    assert item.status == "found"

    restarted = InspectionAndLostFoundManager(engine)
    assert len(restarted.list_inspections(plate_query="DMG")) == 1
    claimed = restarted.update_lost_item_status(item.item_id, status="claimed", claimed_by="Owner")
    assert claimed.status == "claimed"
    assert claimed.claimed_by == "Owner"

    item2 = restarted.report_lost_item(title="Umbrella", category="other", location_found="K2-B02")
    assert restarted.update_lost_item_status(item2.item_id, status="disposed").status == "disposed"
    with pytest.raises(InvalidInputError):
        restarted.update_lost_item_status("lst-missing", status="claimed")

    summary = restarted.summary()
    assert summary.total_inspections == 1
    assert summary.total_lost_items == 2
    assert summary.claimed_lost_items == 1
    assert summary.open_lost_items == 0
    engine.close()


def test_inspections_and_lost_found_api(tmp_path: Path) -> None:
    cfg = ServingConfig(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
        domain_sqlite_path=tmp_path / "domain.db",
    )
    client = AsgiTestClient(create_app(config=cfg))
    op_hdr = _login_headers(client, "operator", "operator-password")

    ins_resp = client.post(
        "/v1/facility/inspections/vehicle",
        headers=op_hdr,
        json={
            "plate_text": "06INSP1",
            "inspector": "op",
            "damaged_zones": ["hood"],
            "severity": "crack",
        },
    )
    assert ins_resp.status_code == 200

    lost_resp = client.post(
        "/v1/facility/lost-found",
        headers=op_hdr,
        json={"title": "Phone", "category": "electronics", "location_found": "K1-A02"},
    )
    assert lost_resp.status_code == 200
    item_id = lost_resp.json()["item_id"]

    upd_resp = client.post(
        f"/v1/facility/lost-found/{item_id}/status",
        headers=op_hdr,
        json={"status": "claimed", "claimed_by": "Ali"},
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["status"] == "claimed"

    sum_resp = client.get("/v1/facility/inspections/summary?plate=06INSP", headers=op_hdr)
    assert sum_resp.status_code == 200
    assert len(sum_resp.json()["inspections"]) == 1
    assert (
        client.post(
            "/v1/facility/lost-found/lst-none/status",
            headers=op_hdr,
            json={"status": "claimed"},
        ).status_code
        == 422
    )
