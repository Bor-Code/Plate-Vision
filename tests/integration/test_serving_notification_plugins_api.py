from collections.abc import Mapping
from pathlib import Path
from typing import Any

from plate_vision.plugins import (
    DiscordWebhookPlugin,
    PluginManager,
    SlackWebhookPlugin,
    TelegramAlertPlugin,
)
from plate_vision.serving.app import AsgiTestClient, create_app


def test_notification_plugins_live_sender_and_validation() -> None:
    sent_requests: list[tuple[str, dict[str, Any]]] = []

    def fake_sender(
        url: str,
        body: Mapping[str, Any],
        timeout_seconds: float,
    ) -> tuple[bool, str]:
        del timeout_seconds
        sent_requests.append((url, dict(body)))
        return True, "HTTP 200"

    mgr = PluginManager()
    tg = TelegramAlertPlugin(sender=fake_sender)
    dc = DiscordWebhookPlugin(sender=fake_sender)
    sl = SlackWebhookPlugin(sender=fake_sender)
    mgr.register(tg)
    mgr.register(dc)
    mgr.register(sl)

    # Dry-run test succeeds without network credentials
    dry_tg = mgr.test_plugin("telegram_alerts", message="hello dry run")
    assert dry_tg.ok is True
    assert "Telegram dry-run" in dry_tg.message

    # Live mode without credentials fails cleanly and logs ok=False
    mgr.set_enabled("telegram_alerts", True)
    mgr.update_config("telegram_alerts", {"dry_run": False, "bot_token": "", "chat_id": ""})
    fail_log = mgr.test_plugin("telegram_alerts", message="missing creds")
    assert fail_log.ok is False
    assert "bot_token" in fail_log.message

    # Live mode with credentials dispatches to sender and filters events
    mgr.update_config(
        "telegram_alerts",
        {"dry_run": False, "bot_token": "tok123", "chat_id": "999"},
    )
    mgr.set_enabled("discord_webhook", True)
    mgr.update_config(
        "discord_webhook",
        {"dry_run": False, "webhook_url": "https://discord.example/hook"},
    )
    mgr.set_enabled("slack_webhook", True)
    mgr.update_config(
        "slack_webhook",
        {"dry_run": False, "webhook_url": "https://slack.example/hook"},
    )

    # Unsubscribed plate_detected is ignored by notification channels
    ignored = mgr.dispatch("plate_detected", {"plate_text": "34IGN001"})
    assert ignored == ()
    assert sent_requests == []

    # Subscribed watchlist_hit sends to all three
    logs = mgr.dispatch(
        "watchlist_hit",
        {"plate_text": "34STL999", "categories": ["stolen"]},
    )
    assert len(logs) == 3
    assert all(entry.ok for entry in logs)
    assert len(sent_requests) == 3
    assert "api.telegram.org/bottok123/sendMessage" in sent_requests[0][0]
    assert sent_requests[1][0] == "https://discord.example/hook"
    assert sent_requests[2][0] == "https://slack.example/hook"


def test_notification_plugins_api_test_endpoint_and_watchlist_dispatch(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "notif_domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "notif_auth.db"))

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

    assert (
        client.post(
            "/v1/plugins/telegram_alerts/test",
            json={"message": "op denied"},
            headers=op_headers,
        ).status_code
        == 403
    )

    plugins_json = client.get("/v1/plugins", headers=admin_headers).json()
    plugin_ids = {p["plugin_id"] for p in plugins_json["plugins"]}
    assert {"audit_tagger", "telegram_alerts", "discord_webhook", "slack_webhook"}.issubset(
        plugin_ids
    )

    for pid in ("telegram_alerts", "discord_webhook", "slack_webhook"):
        resp = client.post(
            f"/v1/plugins/{pid}/test",
            json={"message": f"Channel test for {pid}"},
            headers=admin_headers,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["ok"] is True
        assert body["event_type"] == "test_notification"
        assert pid in body["plugin_id"]

    # Enable discord dry-run and fire anomaly evaluation
    assert (
        client.post(
            "/v1/plugins/discord_webhook/toggle",
            json={"enabled": True},
            headers=admin_headers,
        ).status_code
        == 200
    )
    logs_resp = client.get("/v1/plugins/logs?limit=10", headers=admin_headers)
    assert logs_resp.status_code == 200
    assert logs_resp.json()["count"] >= 3
