from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app


def test_operator_shift_performance_endpoint_aggregates_shifts_and_revenue(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "perf_domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "perf_auth.db"))

    client = AsgiTestClient(create_app())
    op_tok = client.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    base_ts = 1_700_300_000_000
    shift_resp = client.post(
        "/v1/shifts/open",
        json={"operator_username": "operator", "opening_cash": 200.0, "timestamp_ms": base_ts},
        headers=op_headers,
    )
    assert shift_resp.status_code == 200
    shift_id = shift_resp.json()["shift_id"]

    assert (
        client.post(
            "/v1/parking/entry",
            json={"plate_text": "34PRF10", "country_code": "TR", "timestamp_ms": base_ts + 1_000},
            headers=op_headers,
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/v1/parking/exit",
            json={
                "plate_text": "34PRF10",
                "country_code": "TR",
                "timestamp_ms": base_ts + 7_201_000,
            },
            headers=op_headers,
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/v1/shifts/{shift_id}/close",
            json={"closing_note": "end shift", "timestamp_ms": base_ts + 8_000_000},
            headers=op_headers,
        ).status_code
        == 200
    )

    perf = client.get("/v1/shifts/performance", headers=op_headers)
    assert perf.status_code == 200
    body = perf.json()
    assert body["total_shifts"] == 1
    assert body["total_parking_revenue"] > 0.0
    op_row = next(o for o in body["operators"] if o["operator_username"] == "operator")
    assert op_row["shifts_count"] == 1
    assert op_row["closed_shifts_count"] == 1
    assert op_row["total_collected_revenue"] > 0.0
