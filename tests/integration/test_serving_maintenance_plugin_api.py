from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app


def test_scheduled_digest_plugin_purges_expired_and_notifies_enabled_channels(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "mnt_domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "mnt_auth.db"))

    client = AsgiTestClient(create_app())
    admin_tok = client.post(
        "/v1/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["token"]
    op_tok = client.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    admin_headers = {"Authorization": f"Bearer {admin_tok}"}
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    assert client.post("/v1/plugins/maintenance/run", headers=op_headers).status_code == 403

    # Create an already-expired reservation in the past
    assert (
        client.post(
            "/v1/parking/reservations",
            json={
                "plate_text": "34EXP01",
                "slot_code": "A-09",
                "start_epoch_ms": 1_000,
                "end_epoch_ms": 2_000,
            },
            headers=op_headers,
        ).status_code
        == 200
    )

    # Enable telegram dry-run notification channel
    assert (
        client.post(
            "/v1/plugins/telegram_alerts/toggle",
            json={"enabled": True},
            headers=admin_headers,
        ).status_code
        == 200
    )

    run_resp = client.post(
        "/v1/plugins/maintenance/run?now_epoch_ms=50000",
        headers=admin_headers,
    )
    assert run_resp.status_code == 200
    report = run_resp.json()
    assert report["purged_reservations"] == 1
    assert "telegram_alerts" in report["dispatched_channels"]
    assert "Daily Digest:" in report["digest_message"]

    hist = client.get("/v1/plugins/maintenance/history", headers=admin_headers)
    assert hist.status_code == 200
    assert hist.json()["count"] == 1
    assert hist.json()["runs"][0]["run_id"] == report["run_id"]
