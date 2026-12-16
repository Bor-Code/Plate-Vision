from collections.abc import Mapping
from pathlib import Path
from typing import Any

from plate_vision.plugins import AuditTagPlugin, PluginEventType, PluginManager
from plate_vision.serving.app import AsgiTestClient, create_app


class _FailingPlugin:
    plugin_id = "broken_plugin"
    name = "Broken Plugin"
    version = "0.1.0"
    description = "Intentionally raises to verify isolation."
    default_enabled = True

    def default_config(self) -> dict[str, Any]:
        return {}

    def handle_event(
        self,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
        config: Mapping[str, Any],
    ) -> str | None:
        del payload, config
        raise RuntimeError(f"boom:{event_type}")


def test_plugin_manager_isolation_and_sqlite_persistence(tmp_path: Path) -> None:
    db_file = tmp_path / "plugins.db"
    m1 = PluginManager(db_path=db_file)
    m1.register(AuditTagPlugin())
    m1.register(_FailingPlugin())

    logs = m1.dispatch("parking_entry", {"plate_text": "34PLT123"})
    assert len(logs) == 2
    assert logs[0].plugin_id == "audit_tagger"
    assert logs[0].ok is True
    assert logs[1].plugin_id == "broken_plugin"
    assert logs[1].ok is False
    assert "boom:parking_entry" in logs[1].message

    m1.set_enabled("broken_plugin", False)
    m1.update_config("audit_tagger", {"tag_prefix": "VIP-LOG"})

    m2 = PluginManager(db_path=db_file)
    m2.register(AuditTagPlugin())
    m2.register(_FailingPlugin())
    broken_meta = m2.get_plugin("broken_plugin")
    assert broken_meta.enabled is False
    audit_meta = m2.get_plugin("audit_tagger")
    assert audit_meta.config["tag_prefix"] == "VIP-LOG"
    assert isinstance(m2.get_plugin_instance("audit_tagger"), AuditTagPlugin)


def test_serving_plugins_api_rbac_lifecycle_hooks_and_persistence(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    domain_db = tmp_path / "domain.db"
    auth_db = tmp_path / "auth.db"
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(domain_db))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(auth_db))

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

    # Operator blocked from /v1/plugins endpoints
    assert client.get("/v1/plugins", headers=op_headers).status_code == 403
    assert client.get("/v1/plugins/logs", headers=op_headers).status_code == 403
    assert (
        client.post(
            "/v1/plugins/audit_tagger/toggle",
            json={"enabled": False},
            headers=op_headers,
        ).status_code
        == 403
    )

    # Admin lists plugins
    listed = client.get("/v1/plugins", headers=admin_headers)
    assert listed.status_code == 200
    assert listed.json()["count"] >= 1
    assert any(p["plugin_id"] == "audit_tagger" for p in listed.json()["plugins"])

    # Unknown plugin returns structured 422
    bad_toggle = client.post(
        "/v1/plugins/missing_plugin/toggle",
        json={"enabled": True},
        headers=admin_headers,
    )
    assert bad_toggle.status_code == 422

    # Admin updates config and dispatches lifecycle events
    cfg_resp = client.post(
        "/v1/plugins/audit_tagger/config",
        json={"config": {"tag_prefix": "GATE1"}},
        headers=admin_headers,
    )
    assert cfg_resp.status_code == 200
    assert cfg_resp.json()["config"]["tag_prefix"] == "GATE1"

    assert (
        client.post(
            "/v1/parking/entry",
            json={
                "plate_text": "34PLG101",
                "country_code": "TR",
                "timestamp_ms": 1_700_000_000_000,
            },
            headers=op_headers,
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/v1/parking/exit",
            json={
                "plate_text": "34PLG101",
                "country_code": "TR",
                "timestamp_ms": 1_700_000_900_000,
            },
            headers=op_headers,
        ).status_code
        == 200
    )
    shift_resp = client.post(
        "/v1/shifts/open",
        json={"operator_username": "operator", "opening_cash": 100.0},
        headers=op_headers,
    )
    assert shift_resp.status_code == 200
    shift_id = shift_resp.json()["shift_id"]
    assert (
        client.post(
            f"/v1/shifts/{shift_id}/close",
            json={"closing_note": "done"},
            headers=op_headers,
        ).status_code
        == 200
    )

    logs_resp = client.get("/v1/plugins/logs?limit=20", headers=admin_headers)
    assert logs_resp.status_code == 200
    events = [item["event_type"] for item in logs_resp.json()["logs"]]
    assert "parking_entry" in events
    assert "parking_exit" in events
    assert "shift_closed" in events
    assert any("[GATE1:parking_entry]" in item["message"] for item in logs_resp.json()["logs"])

    # Disable plugin and verify persistence across restart
    off_resp = client.post(
        "/v1/plugins/audit_tagger/toggle",
        json={"enabled": False},
        headers=admin_headers,
    )
    assert off_resp.status_code == 200
    assert off_resp.json()["enabled"] is False

    client2 = AsgiTestClient(create_app())
    admin_tok2 = client2.post(
        "/v1/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["token"]
    listed2 = client2.get("/v1/plugins", headers={"Authorization": f"Bearer {admin_tok2}"}).json()
    tagger2 = next(p for p in listed2["plugins"] if p["plugin_id"] == "audit_tagger")
    assert tagger2["enabled"] is False
    assert tagger2["config"]["tag_prefix"] == "GATE1"
