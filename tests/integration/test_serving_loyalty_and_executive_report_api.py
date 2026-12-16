from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app


def test_loyalty_vip_auto_promotion_and_executive_report(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "loy_domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "loy_auth.db"))

    app = create_app()
    client = AsgiTestClient(app)

    admin_tok = client.post(
        "/v1/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["token"]
    op_tok = client.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    admin_headers = {"Authorization": f"Bearer {admin_tok}"}
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    assert client.get("/v1/plugins/loyalty/summary", headers=op_headers).status_code == 403
    assert client.get("/v1/reports/executive", headers=op_headers).status_code == 403

    # Lower threshold to 3 visits for deterministic test
    cfg_resp = client.post(
        "/v1/plugins/loyalty_vip/config",
        json={"config": {"visit_threshold": 3, "auto_register_subscription": True, "vip_days": 30}},
        headers=admin_headers,
    )
    assert cfg_resp.status_code == 200

    base_ts = 1_700_100_000_000
    for idx in range(3):
        entry_ts = base_ts + idx * 10_000_000
        exit_ts = entry_ts + 7_200_000  # 2 hours paid session
        assert (
            client.post(
                "/v1/parking/entry",
                json={"plate_text": "34LOY001", "country_code": "TR", "timestamp_ms": entry_ts},
                headers=op_headers,
            ).status_code
            == 200
        )
        ex = client.post(
            "/v1/parking/exit",
            json={"plate_text": "34LOY001", "country_code": "TR", "timestamp_ms": exit_ts},
            headers=op_headers,
        )
        assert ex.status_code == 200
        assert ex.json()["session"]["fee_amount"] > 0.0

    subs = client.get("/v1/parking/subscriptions", headers=admin_headers).json()["subscriptions"]
    assert any(s["plate_text"] == "34LOY001" and s["plan_name"] == "loyalty-vip" for s in subs)

    # 4th visit leverages Auto-VIP subscription unlocked at visit 3 -> exit is free!
    entry4 = base_ts + 35_000_000
    exit4 = entry4 + 7_200_000
    assert (
        client.post(
            "/v1/parking/entry",
            json={"plate_text": "34LOY001", "country_code": "TR", "timestamp_ms": entry4},
            headers=op_headers,
        ).status_code
        == 200
    )
    ex4 = client.post(
        "/v1/parking/exit",
        json={"plate_text": "34LOY001", "country_code": "TR", "timestamp_ms": exit4},
        headers=op_headers,
    )
    assert ex4.status_code == 200
    assert ex4.json()["session"]["fee_amount"] == 0.0

    loy_summary = client.get("/v1/plugins/loyalty/summary", headers=admin_headers).json()
    assert loy_summary["threshold_visits"] == 3
    assert loy_summary["total_tracked_plates"] == 1
    assert loy_summary["auto_vip_count"] == 1
    assert loy_summary["records"][0]["visits"] == 4
    assert loy_summary["records"][0]["vip_unlocked"] is True

    exec_rep = client.get("/v1/reports/executive", headers=admin_headers).json()
    assert exec_rep["loyalty_auto_vip_count"] == 1
    assert exec_rep["subscriptions_count"] >= 1
    assert exec_rep["total_revenue"] > 0.0
    assert exec_rep["total_plugins_count"] >= 5
