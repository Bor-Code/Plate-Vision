from pathlib import Path

from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.video.parking import ParkingLotManager, ParkingTariffConfig


def test_parking_zones_capacity_and_visitor_pass_billing(tmp_path: Path) -> None:
    db_path = tmp_path / "domain.db"
    cfg = ServingConfig(domain_sqlite_path=db_path)
    app = create_app(config=cfg)
    client = AsgiTestClient(app)

    admin_login = client.post(
        "/v1/auth/login",
        json={"username": "admin", "password": "admin123"},
    )
    assert admin_login.status_code == 200
    admin_hdrs = {"Authorization": f"Bearer {admin_login.json()['token']}"}

    op_login = client.post(
        "/v1/auth/login",
        json={"username": "operator", "password": "operator123"},
    )
    assert op_login.status_code == 200
    op_hdrs = {"Authorization": f"Bearer {op_login.json()['token']}"}

    manifest = client.get("/manifest.webmanifest")
    assert manifest.status_code == 200
    assert "application/manifest+json" in manifest.headers["content-type"]
    assert manifest.json()["display"] == "standalone"

    op_zone = client.post(
        "/v1/parking/zones",
        json={"zone_id": "B1", "name": "Basement 1", "capacity": 1},
        headers=op_hdrs,
    )
    assert op_zone.status_code == 403

    created_zone = client.post(
        "/v1/parking/zones",
        json={"zone_id": "b1", "name": "Basement 1", "capacity": 1},
        headers=admin_hdrs,
    )
    assert created_zone.status_code == 200
    assert created_zone.json()["zone_id"] == "B1"

    base_ts = 1_700_000_000_000
    visitor_pass = client.post(
        "/v1/parking/visitors",
        json={
            "plate_text": "34VIS10",
            "country_code": "TR",
            "guest_name": "Ali Kaya",
            "zone_id": "B1",
            "valid_until_epoch_ms": base_ts + 4 * 3_600_000,
            "free_minutes": 120.0,
        },
        headers=op_hdrs,
    )
    assert visitor_pass.status_code == 200

    entry_one = client.post(
        "/v1/parking/entry",
        json={"plate_text": "34VIS10", "country_code": "TR", "timestamp_ms": base_ts},
        headers=op_hdrs,
    )
    assert entry_one.status_code == 200
    assert entry_one.json()["open_barrier"] is True
    assert entry_one.json()["session"]["zone_id"] == "B1"

    entry_two = client.post(
        "/v1/parking/entry",
        json={
            "plate_text": "34BLK02",
            "country_code": "TR",
            "timestamp_ms": base_ts + 1000,
            "zone_id": "B1",
        },
        headers=op_hdrs,
    )
    assert entry_two.status_code == 200
    assert entry_two.json()["open_barrier"] is False
    assert entry_two.json()["reason"] == "zone_full"

    zones_res = client.get("/v1/parking/zones", headers=op_hdrs)
    assert zones_res.status_code == 200
    assert zones_res.json()["zones"][0]["occupied"] == 1

    exit_free = client.post(
        "/v1/parking/exit",
        json={
            "plate_text": "34VIS10",
            "country_code": "TR",
            "timestamp_ms": base_ts + 90 * 60_000,
        },
        headers=op_hdrs,
    )
    assert exit_free.status_code == 200
    assert exit_free.json()["session"]["fee_amount"] == 0.0

    # Re-enter and stay 150 minutes -> only 30 minutes billable (1 hour = 50.0 TRY)
    re_entry = client.post(
        "/v1/parking/entry",
        json={"plate_text": "34VIS10", "country_code": "TR", "timestamp_ms": base_ts + 100_000_000},
        headers=op_hdrs,
    )
    assert re_entry.status_code == 200

    re_exit = client.post(
        "/v1/parking/exit",
        json={
            "plate_text": "34VIS10",
            "country_code": "TR",
            "timestamp_ms": base_ts + 100_000_000 + 150 * 60_000,
        },
        headers=op_hdrs,
    )
    # After valid_until (+4h from base_ts), pass is expired so normal 150m (3h = 150 TRY) applies
    assert re_exit.status_code == 200
    assert re_exit.json()["session"]["fee_amount"] == 150.0

    reloaded = ParkingLotManager(tariff=ParkingTariffConfig(), db_path=db_path)
    assert reloaded.list_zones()[0].zone_id == "B1"
    assert len(reloaded.list_visitor_passes()) == 1

    op_del = client.request(
        "DELETE",
        "/v1/parking/visitors?plate_text=34VIS10&country_code=TR",
        headers=op_hdrs,
    )
    assert op_del.status_code == 403

    admin_del = client.request(
        "DELETE",
        "/v1/parking/visitors?plate_text=34VIS10&country_code=TR",
        headers=admin_hdrs,
    )
    assert admin_del.status_code == 200
    assert admin_del.json()["removed"] is True
