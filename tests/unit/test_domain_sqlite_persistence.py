from pathlib import Path

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.video.enforcement import (
    EnforcementZoneRule,
    SignalPhase,
    TrafficEnforcementEngine,
    ViolationObservation,
    ViolationType,
)
from plate_vision.video.parking import ParkingLotManager
from plate_vision.video.toll import (
    TollAccount,
    TollGantryEngine,
    TollTransactionStatus,
    VehicleTollClass,
)


def test_toll_engine_persists_accounts_transactions_and_cooldown_across_restarts(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "domain.db"
    engine_1 = TollGantryEngine(db_path=db_file)
    engine_1.register_account(
        TollAccount(
            plate_text="34abc123",
            country_code="TR",
            vehicle_class=VehicleTollClass.PASSENGER,
            balance=100.0,
        )
    )
    engine_1.top_up_account("34ABC123", 50.0, country_code="TR")
    tx_1 = engine_1.process_passage("34ABC123", timestamp_ms=10_000, country_code="TR")
    assert tx_1.status == TollTransactionStatus.PAID_PREPAID
    assert tx_1.transaction_id.endswith("_tx_000001")

    engine_2 = TollGantryEngine(db_path=db_file)
    reloaded_account = engine_2.get_account("34ABC123", country_code="TR")
    assert reloaded_account is not None
    assert reloaded_account.balance == pytest.approx(115.0)

    tx_dup = engine_2.process_passage("34ABC123", timestamp_ms=15_000, country_code="TR")
    assert tx_dup.status == TollTransactionStatus.DUPLICATE_IGNORED
    assert tx_dup.transaction_id.endswith("_tx_000002")

    summary = engine_2.summary()
    assert summary.total_passages == 2
    assert summary.paid_prepaid_count == 1
    assert summary.duplicate_ignored_count == 1
    assert summary.total_collected_revenue == pytest.approx(35.0)


def test_enforcement_engine_persists_rules_exemptions_tickets_and_counters(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "domain.db"
    rule = EnforcementZoneRule(
        zone_id="cam_red_01",
        violation_type=ViolationType.RED_LIGHT,
        fine_amount=1500.0,
        red_light_grace_ms=400,
        cooldown_seconds=60.0,
        min_confidence=0.80,
    )
    engine_1 = TrafficEnforcementEngine(rules=[rule], db_path=db_file)
    engine_1.add_exempt_plate("06GOV001", country_code="TR")

    low_conf = engine_1.evaluate(
        ViolationObservation(
            zone_id="cam_red_01",
            plate_text="34XYZ99",
            timestamp_ms=10_000,
            confidence=0.50,
            signal_phase=SignalPhase.RED,
            signal_elapsed_ms=900,
        )
    )
    assert low_conf is None

    ticket_1 = engine_1.evaluate(
        ViolationObservation(
            zone_id="cam_red_01",
            plate_text="34XYZ99",
            timestamp_ms=20_000,
            confidence=0.95,
            signal_phase=SignalPhase.RED,
            signal_elapsed_ms=900,
        )
    )
    assert ticket_1 is not None
    assert ticket_1.ticket_id == "cam_red_01_tkt_000001"

    engine_2 = TrafficEnforcementEngine(rules=[rule], db_path=db_file)
    exempt_skip = engine_2.evaluate(
        ViolationObservation(
            zone_id="cam_red_01",
            plate_text="06GOV001",
            timestamp_ms=25_000,
            confidence=0.95,
            signal_phase=SignalPhase.RED,
            signal_elapsed_ms=900,
        )
    )
    assert exempt_skip is None

    cooldown_skip = engine_2.evaluate(
        ViolationObservation(
            zone_id="cam_red_01",
            plate_text="34XYZ99",
            timestamp_ms=30_000,
            confidence=0.95,
            signal_phase=SignalPhase.RED,
            signal_elapsed_ms=900,
        )
    )
    assert cooldown_skip is None

    ticket_2 = engine_2.evaluate(
        ViolationObservation(
            zone_id="cam_red_01",
            plate_text="34XYZ99",
            timestamp_ms=100_000,
            confidence=0.95,
            signal_phase=SignalPhase.RED,
            signal_elapsed_ms=900,
        )
    )
    assert ticket_2 is not None
    assert ticket_2.ticket_id == "cam_red_01_tkt_000002"

    summary = engine_2.summary()
    assert summary.total_observations == 5
    assert summary.tickets_issued == 2
    assert summary.low_confidence_skipped == 1
    assert summary.exempt_skipped == 1
    assert summary.cooldown_skipped == 1
    assert summary.total_fine_amount == pytest.approx(3000.0)


def test_parking_manager_persists_active_and_closed_sessions(tmp_path: Path) -> None:
    db_file = tmp_path / "domain.db"
    mgr_1 = ParkingLotManager(db_path=db_file)
    entry_1 = mgr_1.record_entry("34PRK10", timestamp_ms=0)
    entry_2 = mgr_1.record_entry("34PRK20", timestamp_ms=60_000)
    assert entry_1.open_barrier is True
    assert entry_2.open_barrier is True
    assert entry_1.session is not None
    assert entry_1.session.session_id == "sess_000001"

    mgr_2 = ParkingLotManager(db_path=db_file)
    assert mgr_2.occupancy_count == 2
    exit_1 = mgr_2.record_exit("34PRK10", timestamp_ms=3_600_000)
    assert exit_1.open_barrier is True
    assert exit_1.session is not None
    assert exit_1.session.fee_amount == pytest.approx(50.0)

    entry_3 = mgr_2.record_entry("34PRK30", timestamp_ms=3_660_000)
    assert entry_3.session is not None
    assert entry_3.session.session_id == "sess_000003"

    mgr_3 = ParkingLotManager(db_path=db_file)
    assert mgr_3.occupancy_count == 2
    assert len(mgr_3.closed_sessions()) == 1
    assert mgr_3.total_revenue() == pytest.approx(50.0)


def test_serving_app_persists_domain_state_via_env_and_config(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "serving_domain.db"
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(db_file))

    client_1 = AsgiTestClient(create_app())
    assert (
        client_1.post(
            "/v1/parking/entry",
            json={"plate_text": "34APP01", "country_code": "TR", "timestamp_ms": 0},
        ).status_code
        == 200
    )
    assert (
        client_1.post(
            "/v1/toll/account",
            json={
                "plate_text": "34APP01",
                "country_code": "TR",
                "vehicle_class": "passenger",
                "balance": 120.0,
            },
        ).status_code
        == 200
    )
    assert (
        client_1.post(
            "/v1/enforcement/rule",
            json={
                "zone_id": "z_api",
                "violation_type": "bus_lane",
                "fine_amount": 900.0,
            },
        ).status_code
        == 200
    )

    client_2 = AsgiTestClient(create_app(config=ServingConfig(domain_sqlite_path=db_file)))
    parking_status = client_2.get("/v1/parking/status")
    assert parking_status.status_code == 200
    assert parking_status.json()["occupancy_count"] == 1

    passage = client_2.post(
        "/v1/toll/passage",
        json={"plate_text": "34APP01", "country_code": "TR", "timestamp_ms": 43_200_000},
    )
    assert passage.status_code == 200
    assert passage.json()["status"] == "paid_prepaid"

    ticket_resp = client_2.post(
        "/v1/enforcement/evaluate",
        json={
            "zone_id": "z_api",
            "plate_text": "34APP01",
            "country_code": "TR",
            "timestamp_ms": 1_000,
            "confidence": 0.92,
        },
    )
    assert ticket_resp.status_code == 200
    assert ticket_resp.json()["issued"] is True
