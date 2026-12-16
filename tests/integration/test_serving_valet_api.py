from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app


def test_valet_key_tracker_lifecycle_and_sqlite_persistence(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "valet_domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "valet_auth.db"))

    c1 = AsgiTestClient(create_app())
    op_tok = c1.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    checked_in = c1.post(
        "/v1/valet/check-in",
        json={
            "plate_text": "34VAL88",
            "country_code": "TR",
            "key_slot": "K-14",
            "park_spot": "V-07",
            "driver_name": "Murat",
            "customer_phone": "+905550001122",
        },
        headers=op_headers,
    )
    assert checked_in.status_code == 200
    vid = checked_in.json()["valet_id"]
    assert checked_in.json()["status"] == "parked"

    req = c1.post(f"/v1/valet/{vid}/request", headers=op_headers)
    assert req.status_code == 200
    assert req.json()["status"] == "requested"

    c2 = AsgiTestClient(create_app())
    op_tok2 = c2.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    op_headers2 = {"Authorization": f"Bearer {op_tok2}"}
    listed = c2.get("/v1/valet/tickets?status=requested", headers=op_headers2).json()
    assert listed["count"] == 1
    assert listed["tickets"][0]["key_slot"] == "K-14"

    delivered = c2.post(f"/v1/valet/{vid}/deliver", headers=op_headers2)
    assert delivered.status_code == 200
    assert delivered.json()["status"] == "delivered"
