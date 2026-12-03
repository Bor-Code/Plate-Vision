from plate_vision.serving import AsgiTestClient, create_app
from plate_vision.video import TrafficEnforcementEngine


def test_serving_traffic_enforcement_endpoints_end_to_end() -> None:
    app = create_app(enforcement_engine=TrafficEnforcementEngine())
    client = AsgiTestClient(app)

    res_rule = client.post(
        "/v1/enforcement/rule",
        json={
            "zone_id": "junction_01",
            "violation_type": "red_light",
            "fine_amount": 1500.0,
            "red_light_grace_ms": 500,
            "cooldown_seconds": 60.0,
            "min_confidence": 0.80,
        },
    )
    assert res_rule.status_code == 200
    assert res_rule.json()["zone_id"] == "junction_01"

    res_dup_rule = client.post(
        "/v1/enforcement/rule",
        json={
            "zone_id": "junction_01",
            "violation_type": "red_light",
            "fine_amount": 1500.0,
        },
    )
    assert res_dup_rule.status_code == 500

    res_exempt = client.post(
        "/v1/enforcement/exempt",
        json={"plate_text": "34-AMB-112", "country_code": "TR"},
    )
    assert res_exempt.status_code == 200
    assert res_exempt.json()["plate_text"] == "34AMB112"

    t0 = 1_700_000_000_000
    res_green = client.post(
        "/v1/enforcement/evaluate",
        json={
            "zone_id": "junction_01",
            "plate_text": "34ABC123",
            "timestamp_ms": t0,
            "confidence": 0.95,
            "signal_phase": "green",
            "signal_elapsed_ms": 2000,
        },
    )
    assert res_green.status_code == 200
    assert res_green.json()["issued"] is False
    assert res_green.json()["ticket"] is None

    res_red = client.post(
        "/v1/enforcement/evaluate",
        json={
            "zone_id": "junction_01",
            "plate_text": "34-ABC-123",
            "timestamp_ms": t0 + 2000,
            "confidence": 0.95,
            "frame_indices": [10, 11],
            "signal_phase": "red",
            "signal_elapsed_ms": 1500,
            "speed_kmh": 62.5,
        },
    )
    assert res_red.status_code == 200
    assert res_red.json()["issued"] is True
    assert res_red.json()["ticket"]["plate_text"] == "34ABC123"
    assert res_red.json()["ticket"]["fine_amount"] == 1500.0

    res_cooldown = client.post(
        "/v1/enforcement/evaluate",
        json={
            "zone_id": "junction_01",
            "plate_text": "34ABC123",
            "timestamp_ms": t0 + 10_000,
            "confidence": 0.95,
            "signal_phase": "red",
            "signal_elapsed_ms": 3000,
        },
    )
    assert res_cooldown.status_code == 200
    assert res_cooldown.json()["issued"] is False

    res_exempt_eval = client.post(
        "/v1/enforcement/evaluate",
        json={
            "zone_id": "junction_01",
            "plate_text": "34AMB112",
            "timestamp_ms": t0 + 15_000,
            "confidence": 0.95,
            "signal_phase": "red",
            "signal_elapsed_ms": 3000,
        },
    )
    assert res_exempt_eval.status_code == 200
    assert res_exempt_eval.json()["issued"] is False

    res_tickets = client.get("/v1/enforcement/tickets")
    assert res_tickets.status_code == 200
    assert res_tickets.json()["count"] == 1

    res_summary = client.get("/v1/enforcement/summary")
    assert res_summary.status_code == 200
    summary = res_summary.json()
    assert summary["total_observations"] == 4
    assert summary["tickets_issued"] == 1
    assert summary["exempt_skipped"] == 1
    assert summary["grace_or_compliant_skipped"] == 1
    assert summary["cooldown_skipped"] == 1
    assert summary["total_fine_amount"] == 1500.0
