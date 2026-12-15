from datetime import UTC, datetime
from pathlib import Path

from plate_vision.config.schema import ServingConfig
from plate_vision.serving.alert_rules import AnomalyRuleEngine
from plate_vision.serving.app import AsgiTestClient, create_app


def test_anomaly_rules_overstay_night_rapid_and_permissions(tmp_path: Path) -> None:
    db_path = tmp_path / "domain.db"
    app = create_app(config=ServingConfig(domain_sqlite_path=db_path))
    client = AsgiTestClient(app)

    admin_token = client.post(
        "/v1/auth/login",
        json={"username": "admin", "password": "admin123"},
    ).json()["token"]
    op_token = client.post(
        "/v1/auth/login",
        json={"username": "operator", "password": "operator123"},
    ).json()["token"]
    admin_hdrs = {"Authorization": f"Bearer {admin_token}"}
    op_hdrs = {"Authorization": f"Bearer {op_token}"}

    assert client.get("/v1/alerts/rules", headers=op_hdrs).status_code == 403

    r_over = client.post(
        "/v1/alerts/rules",
        json={"rule_id": "over_60m", "rule_type": "overstay", "threshold_minutes": 60.0},
        headers=admin_hdrs,
    )
    assert r_over.status_code == 200

    r_night = client.post(
        "/v1/alerts/rules",
        json={
            "rule_id": "night_0_5",
            "rule_type": "night_entry",
            "start_hour_utc": 0,
            "end_hour_utc": 5,
        },
        headers=admin_hdrs,
    )
    assert r_night.status_code == 200

    r_rapid = client.post(
        "/v1/alerts/rules",
        json={
            "rule_id": "rapid_2x",
            "rule_type": "rapid_reentry",
            "window_minutes": 120.0,
            "max_events_in_window": 2,
        },
        headers=admin_hdrs,
    )
    assert r_rapid.status_code == 200

    night_ts_ms = int(datetime(2026, 6, 1, 2, 15, tzinfo=UTC).timestamp() * 1000)
    assert (
        client.post(
            "/v1/parking/entry",
            json={"plate_text": "34NGT01", "country_code": "TR", "timestamp_ms": night_ts_ms},
        ).status_code
        == 200
    )

    # Second vehicle enters & exits quickly then re-enters inside 30 min window
    assert (
        client.post(
            "/v1/parking/entry",
            json={
                "plate_text": "34RPD02",
                "country_code": "TR",
                "timestamp_ms": night_ts_ms + 60_000,
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/v1/parking/exit",
            json={
                "plate_text": "34RPD02",
                "country_code": "TR",
                "timestamp_ms": night_ts_ms + 120_000,
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/v1/parking/entry",
            json={
                "plate_text": "34RPD02",
                "country_code": "TR",
                "timestamp_ms": night_ts_ms + 180_000,
            },
        ).status_code
        == 200
    )

    eval_ts_ms = night_ts_ms + 90 * 60_000
    ev = client.post(
        "/v1/alerts/evaluate",
        json={"now_epoch_ms": eval_ts_ms},
        headers=admin_hdrs,
    )
    assert ev.status_code == 200
    alerts = ev.json()["alerts"]
    types_hit = {a["rule_type"] for a in alerts}
    assert {"overstay", "night_entry", "rapid_reentry"} <= types_hit

    recent_sse = client.get("/v1/events/recent?limit=20").json()["events"]
    assert any(item["event_type"] == "anomaly_alert" for item in recent_sse)

    reloaded = AnomalyRuleEngine(db_path=db_path)
    assert len(reloaded.list_rules()) == 3

    deleted = client.request("DELETE", "/v1/alerts/rules/night_0_5", headers=admin_hdrs)
    assert deleted.status_code == 200
    assert deleted.json()["removed"] is True
