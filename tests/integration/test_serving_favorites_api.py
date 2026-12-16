from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app


def test_operator_favorites_api_and_sqlite_persistence(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "fav_domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "fav_auth.db"))

    c1 = AsgiTestClient(create_app())
    op_tok = c1.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    created = c1.post(
        "/v1/operator/favorites",
        json={
            "plate_text": "34AMB112",
            "country_code": "TR",
            "label": "Ambulance",
            "default_zone": "MAIN",
        },
        headers=op_headers,
    )
    assert created.status_code == 200
    assert created.json()["label"] == "Ambulance"

    c2 = AsgiTestClient(create_app())
    op_tok2 = c2.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    op_headers2 = {"Authorization": f"Bearer {op_tok2}"}
    listed = c2.get("/v1/operator/favorites", headers=op_headers2).json()
    assert listed["count"] == 1
    assert listed["favorites"][0]["plate_text"] == "34AMB112"

    removed = c2.request("DELETE", "/v1/operator/favorites/34AMB112", headers=op_headers2)
    assert removed.status_code == 200
    assert removed.json()["removed"] is True
    assert c2.get("/v1/operator/favorites", headers=op_headers2).json()["count"] == 0
