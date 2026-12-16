import time
from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.auth import is_admin_only_path


def test_operator_hub_plugins_notes_persistence_and_rbac_boundaries(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    domain_db = tmp_path / "op_domain.db"
    auth_db = tmp_path / "op_auth.db"
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(domain_db))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(auth_db))

    app1 = create_app()
    c1 = AsgiTestClient(app1)

    # Invalid session token returns 401; operator routes stay non-admin
    assert (
        c1.get("/v1/operator/plugins", headers={"Authorization": "Bearer bad-tok"}).status_code
        == 401
    )
    assert is_admin_only_path("/v1/operator/plugins", "GET") is False
    assert is_admin_only_path("/v1/plugins", "GET") is True

    op_tok = c1.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    admin_tok = c1.post(
        "/v1/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["token"]
    op_headers = {"Authorization": f"Bearer {op_tok}"}
    admin_headers = {"Authorization": f"Bearer {admin_tok}"}

    # Admin-only paths stay strictly locked for operator
    assert c1.get("/v1/plugins", headers=op_headers).status_code == 403
    assert c1.get("/v1/reports/executive", headers=op_headers).status_code == 403
    assert c1.get("/v1/admin/diagnostics", headers=op_headers).status_code == 403

    # Operator can list and run built-in operator plugins
    listed = c1.get("/v1/operator/plugins", headers=op_headers)
    assert listed.status_code == 200
    ids = {p["plugin_id"] for p in listed.json()["plugins"]}
    assert {"quick_gate_assistant", "plate_ocr_fixer", "fee_estimator"}.issubset(ids)

    # Unknown plugin returns structured 422
    assert (
        c1.post(
            "/v1/operator/plugins/does_not_exist/run",
            json={"plate_text": "34ABC123"},
            headers=op_headers,
        ).status_code
        == 422
    )

    # Add VIP subscription as admin & check fee_estimator + quick_gate_assistant as operator
    assert (
        c1.post(
            "/v1/parking/subscriptions",
            json={
                "plate_text": "34VIP777",
                "country_code": "TR",
                "holder_name": "VIP Guest",
                "plan_name": "vip",
                "valid_until_epoch_ms": int(time.time() * 1000) + 30 * 86_400_000,
                "free_parking": True,
            },
            headers=admin_headers,
        ).status_code
        == 200
    )
    gate_vip = c1.post(
        "/v1/operator/plugins/quick_gate_assistant/run",
        json={"plate_text": "34VIP777", "country_code": "TR"},
        headers=op_headers,
    )
    assert gate_vip.status_code == 200
    assert gate_vip.json()["badge"] == "VIP"

    # Regular vehicle entry & quick_gate_assistant inside check + watchlist alert check
    assert (
        c1.post(
            "/v1/parking/entry",
            json={
                "plate_text": "34REG101",
                "country_code": "TR",
                "timestamp_ms": 1_700_000_000_000,
            },
            headers=op_headers,
        ).status_code
        == 200
    )
    gate_in = c1.post(
        "/v1/operator/plugins/quick_gate_assistant/run",
        json={"plate_text": "34REG101", "country_code": "TR"},
        headers=op_headers,
    )
    assert gate_in.status_code == 200
    assert gate_in.json()["badge"] == "INSIDE"

    fee_regular = c1.post(
        "/v1/operator/plugins/fee_estimator/run",
        json={"plate_text": "34REG101", "country_code": "TR", "duration_minutes": 120.0},
        headers=op_headers,
    )
    assert fee_regular.status_code == 200
    assert fee_regular.json()["details"]["estimated_fee"] > 0.0

    fee_vip = c1.post(
        "/v1/operator/plugins/fee_estimator/run",
        json={"plate_text": "34VIP777", "country_code": "TR", "duration_minutes": 180.0},
        headers=op_headers,
    )
    assert fee_vip.status_code == 200
    assert fee_vip.json()["badge"] == "FREE"
    assert fee_vip.json()["details"]["estimated_fee"] == 0.0

    ocr_fix = c1.post(
        "/v1/operator/plugins/plate_ocr_fixer/run",
        json={"plate_text": "34abc123", "country_code": "TR"},
        headers=op_headers,
    )
    assert ocr_fix.status_code == 200
    assert ocr_fix.json()["details"]["corrected_text"] == "34ABC123"

    # Operator uses watchlist check, profile validation, and country detect
    assert (
        c1.post(
            "/v1/watchlist/check",
            json={"plate_text": "34REG101", "country_code": "TR"},
            headers=op_headers,
        ).status_code
        == 200
    )
    assert (
        c1.post(
            "/v1/profiles/validate",
            json={"plate_text": "34ABC123", "country_code": "TR"},
            headers=op_headers,
        ).status_code
        == 200
    )

    # Operator creates shift notes and verifies SQLite persistence + delete
    note1 = c1.post(
        "/v1/operator/notes",
        json={
            "author": "operator",
            "plate_text": "34REG101",
            "priority": "urgent",
            "content": "Barrier sensor cleaned at shift start",
        },
        headers=op_headers,
    )
    assert note1.status_code == 200
    note_id = note1.json()["note_id"]

    c2 = AsgiTestClient(create_app())
    op_tok2 = c2.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    op_headers2 = {"Authorization": f"Bearer {op_tok2}"}
    notes_after = c2.get("/v1/operator/notes", headers=op_headers2).json()
    assert notes_after["count"] == 1
    assert notes_after["notes"][0]["note_id"] == note_id
    assert notes_after["notes"][0]["priority"] == "urgent"

    deleted = c2.request("DELETE", f"/v1/operator/notes/{note_id}", headers=op_headers2)
    assert deleted.status_code == 200
    assert deleted.json()["removed"] is True
    assert c2.get("/v1/operator/notes", headers=op_headers2).json()["count"] == 0
