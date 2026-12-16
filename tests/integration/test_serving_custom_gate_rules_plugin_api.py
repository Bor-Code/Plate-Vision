from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app


def test_custom_gate_rules_plugin_creates_urgent_notes_and_persists(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "rules_domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "rules_auth.db"))

    client1 = AsgiTestClient(create_app())
    admin_tok = client1.post(
        "/v1/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["token"]
    op_tok = client1.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    admin_headers = {"Authorization": f"Bearer {admin_tok}"}
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    assert client1.get("/v1/plugins/rules", headers=op_headers).status_code == 403

    created = client1.post(
        "/v1/plugins/rules",
        json={
            "name": "Foreign Plate Alert",
            "condition_type": "country_not_in",
            "condition_value": "TR",
            "action_type": "create_urgent_note",
            "enabled": True,
        },
        headers=admin_headers,
    )
    assert created.status_code == 200
    rule_id = created.json()["rule_id"]

    # Parking entry for non-TR plate fires the IFTTT plugin and writes an urgent operator note
    assert (
        client1.post(
            "/v1/parking/entry",
            json={"plate_text": "BDE1234", "country_code": "DE", "timestamp_ms": 1_700_000_000_000},
            headers=op_headers,
        ).status_code
        == 200
    )

    notes = client1.get("/v1/operator/notes", headers=op_headers).json()["notes"]
    assert any(n["priority"] == "urgent" and "Foreign Plate Alert" in n["content"] for n in notes)

    # Evaluate endpoint tests arbitrary payload
    eval_resp = client1.post(
        "/v1/plugins/rules/evaluate",
        json={"event_type": "parking_entry", "plate_text": "FF999", "country_code": "FR"},
        headers=admin_headers,
    )
    assert eval_resp.status_code == 200
    assert eval_resp.json()["count"] == 1

    # Reload confirms SQLite persistence, then delete removes rule
    client2 = AsgiTestClient(create_app())
    admin_tok2 = client2.post(
        "/v1/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["token"]
    admin_headers2 = {"Authorization": f"Bearer {admin_tok2}"}
    assert client2.get("/v1/plugins/rules", headers=admin_headers2).json()["count"] == 1
    assert (
        client2.request(
            "DELETE",
            f"/v1/plugins/rules/{rule_id}",
            headers=admin_headers2,
        ).json()["removed"]
        is True
    )
