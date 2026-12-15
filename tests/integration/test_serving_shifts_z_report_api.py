from pathlib import Path

from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.shifts import ShiftManager


def test_operator_shifts_z_report_and_sqlite_persistence(tmp_path: Path) -> None:
    db_path = tmp_path / "domain.db"
    cfg = ServingConfig(domain_sqlite_path=db_path)
    app = create_app(config=cfg)
    client = AsgiTestClient(app)

    opened = client.post(
        "/v1/shifts/open",
        json={"operator_username": "operator", "opening_cash": 200.0, "timestamp_ms": 1_000_000},
    )
    assert opened.status_code == 200
    shift_id = opened.json()["shift_id"]

    dup = client.post(
        "/v1/shifts/open",
        json={"operator_username": "operator", "opening_cash": 100.0, "timestamp_ms": 1_000_500},
    )
    assert dup.status_code == 422

    entry = client.post(
        "/v1/parking/entry",
        json={"plate_text": "34SHF01", "country_code": "TR", "timestamp_ms": 1_100_000},
    )
    assert entry.status_code == 200

    # Stay 90 minutes -> 2 hours -> 100 TRY
    exit_res = client.post(
        "/v1/parking/exit",
        json={
            "plate_text": "34SHF01",
            "country_code": "TR",
            "timestamp_ms": 1_100_000 + 90 * 60_000,
        },
    )
    assert exit_res.status_code == 200
    assert exit_res.json()["session"]["fee_amount"] == 100.0

    closed = client.post(
        f"/v1/shifts/{shift_id}/close",
        json={"closing_note": "evening handover", "timestamp_ms": 1_100_000 + 120 * 60_000},
    )
    assert closed.status_code == 200
    rep = closed.json()
    assert rep["shift"]["entries_count"] == 1
    assert rep["shift"]["exits_count"] == 1
    assert rep["shift"]["paid_exits"] == 1
    assert rep["shift"]["collected_revenue"] == 100.0
    assert rep["shift"]["expected_drawer_total"] == 300.0
    assert len(rep["summary_lines"]) >= 5

    listed = client.get("/v1/shifts?limit=10")
    assert listed.status_code == 200
    assert listed.json()["count"] == 1

    reloaded = ShiftManager(db_path=db_path)
    shifts = reloaded.list_shifts()
    assert len(shifts) == 1
    assert shifts[0].is_open is False
    assert shifts[0].expected_drawer_total == 300.0
