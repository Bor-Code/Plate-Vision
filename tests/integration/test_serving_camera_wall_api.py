from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app


def test_camera_monitoring_wall_endpoint_aggregates_dispatches_and_tamper(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "wall_domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "wall_auth.db"))

    client = AsgiTestClient(create_app())
    op_tok = client.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    assert (
        client.post(
            "/v1/cameras",
            json={
                "camera_id": "cam-in-1",
                "name": "North Gate",
                "stream_url": "rtsp://192.168.1.10/cam1",
                "gate_direction": "entry",
                "auto_barrier": True,
                "country_code": "TR",
            },
            headers=op_headers,
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/v1/cameras/cam-in-1/trigger",
            json={
                "plate_text": "34WAL101",
                "country_code": "TR",
                "timestamp_ms": 1_700_000_000_000,
            },
            headers=op_headers,
        ).status_code
        == 200
    )

    wall = client.get("/v1/cameras/wall", headers=op_headers)
    assert wall.status_code == 200
    body = wall.json()
    assert body["count"] == 1
    tile = body["tiles"][0]
    assert tile["camera_id"] == "cam-in-1"
    assert tile["last_plate"] == "34WAL101"
    assert tile["last_action"] == "opened"
    assert tile["tamper_alert"] is False
