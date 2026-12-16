from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app


def test_security_incidents_lifecycle_and_sqlite_persistence(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "inc_domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "inc_auth.db"))

    c1 = AsgiTestClient(create_app())
    op_tok = c1.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    created = c1.post(
        "/v1/incidents",
        json={
            "plate_text": "34INC99",
            "country_code": "TR",
            "category": "barrier_damage",
            "severity": "high",
            "reported_by": "operator",
            "description": "Vehicle brushed barrier arm during exit",
            "camera_id": "gate-out-1",
        },
        headers=op_headers,
    )
    assert created.status_code == 200
    iid = created.json()["incident_id"]
    assert created.json()["status"] == "open"

    c2 = AsgiTestClient(create_app())
    op_tok2 = c2.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    op_headers2 = {"Authorization": f"Bearer {op_tok2}"}
    listed = c2.get("/v1/incidents?status=open", headers=op_headers2).json()
    assert listed["count"] == 1
    assert listed["incidents"][0]["incident_id"] == iid

    resolved = c2.post(
        f"/v1/incidents/{iid}/resolve",
        json={"resolution_note": "Inspected sensor and cleared"},
        headers=op_headers2,
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolution_note"] == "Inspected sensor and cleared"
