from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app


def test_parking_tariff_persistence_analytics_and_csv_export(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    db_file = tmp_path / "tariff_domain.db"
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(db_file))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "tariff_auth.db"))

    app1 = create_app()
    c1 = AsgiTestClient(app1)

    admin_tok = c1.post(
        "/v1/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["token"]
    op_tok = c1.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    admin_headers = {"Authorization": f"Bearer {admin_tok}"}
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    # Operator cannot update tariff or access admin analytics/report
    assert (
        c1.post(
            "/v1/parking/tariff",
            json={"hourly_rate": 120.0},
            headers=op_headers,
        ).status_code
        == 403
    )
    assert c1.get("/v1/parking/analytics", headers=op_headers).status_code == 403
    assert c1.get("/v1/parking/report.csv", headers=op_headers).status_code == 403

    # Admin updates tariff cleanly
    updated = c1.post(
        "/v1/parking/tariff",
        json={
            "grace_period_minutes": 10.0,
            "hourly_rate": 80.0,
            "daily_max_rate": 320.0,
            "vip_free_parking": False,
            "currency": "TRY",
        },
        headers=admin_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["hourly_rate"] == 80.0
    assert updated.json()["vip_free_parking"] is False

    # Restart simulation preserves updated tariff from SQLite
    app2 = create_app()
    c2 = AsgiTestClient(app2)
    persisted_tariff = c2.get("/v1/parking/tariff", headers=op_headers)
    assert persisted_tariff.status_code == 200
    assert persisted_tariff.json()["hourly_rate"] == 80.0

    # Record entry + exit using updated tariff (90 min = 2 billed hours = 160.0 TRY)
    t_entry = 1_700_000_000_000
    t_exit = t_entry + 90 * 60 * 1000
    c2.post(
        "/v1/parking/entry",
        json={"plate_text": "34TRF001", "country_code": "TR", "timestamp_ms": t_entry},
        headers=op_headers,
    )
    c2.post(
        "/v1/parking/exit",
        json={"plate_text": "34TRF001", "country_code": "TR", "timestamp_ms": t_exit},
        headers=op_headers,
    )
    # Active session inside window
    c2.post(
        "/v1/parking/entry",
        json={"plate_text": "06TRF002", "country_code": "TR", "timestamp_ms": t_exit + 60_000},
        headers=op_headers,
    )

    analytics = c2.get("/v1/parking/analytics", headers=admin_headers)
    assert analytics.status_code == 200
    rep = analytics.json()
    assert rep["total_entries"] == 2
    assert rep["total_exits"] == 1
    assert rep["active_count"] == 1
    assert rep["total_revenue"] == 160.0
    assert rep["average_fee"] == 160.0
    assert len(rep["hourly_entries"]) >= 1
    assert len(rep["daily_revenue"]) == 1

    # Time-filtered analytics excluding second entry
    filtered = c2.get(
        f"/v1/parking/analytics?since_epoch_ms={t_entry}&until_epoch_ms={t_exit}",
        headers=admin_headers,
    )
    assert filtered.status_code == 200
    assert filtered.json()["total_entries"] == 1

    # Invalid window fails cleanly
    assert (
        c2.get(
            f"/v1/parking/analytics?since_epoch_ms={t_exit}&until_epoch_ms={t_entry}",
            headers=admin_headers,
        ).status_code
        == 422
    )

    csv_resp = c2.get("/v1/parking/report.csv", headers=admin_headers)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "34TRF001" in csv_resp.text
    assert "06TRF002" in csv_resp.text
