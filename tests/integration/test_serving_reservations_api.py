from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.video.reservations import ReservationManager


def test_reservation_manager_sqlite_expiry_and_lookup(tmp_path: Path) -> None:
    db_file = tmp_path / "res.db"
    m1 = ReservationManager(db_path=db_file)
    rec = m1.create_reservation(
        plate_text="34res01",
        country_code="TR",
        slot_code="A-05",
        zone_id="MAIN",
        start_epoch_ms=1_700_000_000_000,
        end_epoch_ms=1_700_010_000_000,
    )
    assert rec.slot_code == "A-05"
    assert m1.find_active_reservation("34RES01", at_epoch_ms=1_700_005_000_000) is not None
    assert m1.find_active_reservation("34RES01", at_epoch_ms=1_700_020_000_000) is None

    m2 = ReservationManager(db_path=db_file)
    assert len(m2.list_reservations()) == 1
    assert m2.purge_expired(now_epoch_ms=1_700_020_000_000) == 1
    assert m2.list_reservations() == ()


def test_serving_reservations_api_and_auto_checkin_on_entry(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "res_domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "res_auth.db"))

    client = AsgiTestClient(create_app())
    op_tok = client.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    now_ms = 1_700_500_000_000
    created = client.post(
        "/v1/parking/reservations",
        json={
            "plate_text": "34RSV22",
            "country_code": "TR",
            "slot_code": "A-07",
            "zone_id": "MAIN",
            "holder_name": "Ali Yilmaz",
            "start_epoch_ms": now_ms,
            "end_epoch_ms": now_ms + 7_200_000,
        },
        headers=op_headers,
    )
    assert created.status_code == 200
    rid = created.json()["reservation_id"]

    active_list = client.get("/v1/parking/reservations", headers=op_headers).json()
    assert active_list["count"] == 1
    assert active_list["reservations"][0]["slot_code"] == "A-07"

    # Entry marks reservation checked_in automatically
    entry_resp = client.post(
        "/v1/parking/entry",
        json={"plate_text": "34RSV22", "country_code": "TR", "timestamp_ms": now_ms + 1_000},
        headers=op_headers,
    )
    assert entry_resp.status_code == 200
    assert entry_resp.json()["open_barrier"] is True
    assert client.get("/v1/parking/reservations", headers=op_headers).json()["count"] == 0

    all_list = client.get(
        "/v1/parking/reservations?include_inactive=true", headers=op_headers
    ).json()
    assert all_list["reservations"][0]["status"] == "checked_in"

    # Second reservation can be cancelled cleanly
    created2 = client.post(
        "/v1/parking/reservations",
        json={"plate_text": "34CAN99", "slot_code": "A-08", "duration_hours": 2.0},
        headers=op_headers,
    ).json()
    del_resp = client.request(
        "DELETE",
        f"/v1/parking/reservations/{created2['reservation_id']}",
        headers=op_headers,
    )
    assert del_resp.status_code == 200
    assert del_resp.json()["cancelled"] is True
    assert rid != created2["reservation_id"]
