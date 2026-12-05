import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.webhooks import UrllibWebhookTransport


def test_serving_auto_configures_webhook_dispatcher_from_config_and_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent_calls: list[tuple[str, bytes, dict[str, str]]] = []

    def _fake_send(
        self: UrllibWebhookTransport,
        url: str,
        body: bytes,
        headers: dict[str, str],
    ) -> int:
        _ = self
        sent_calls.append((url, body, dict(headers)))
        return 204

    monkeypatch.setattr(UrllibWebhookTransport, "send", _fake_send)

    cfg = ServingConfig(
        webhook_endpoint_url="https://hooks.internal/plates",
        webhook_signing_secret="cfg-secret",
        webhook_max_retries=1,
        webhook_timeout_seconds=2.5,
    )
    app_cfg = create_app(config=cfg)
    client_cfg = AsgiTestClient(app_cfg)
    resp_cfg = client_cfg.post(
        "/v1/webhooks/test",
        json={"plate_text": "34CFG70", "country_code": "TR", "note": "cfg"},
    )
    assert resp_cfg.status_code == 200
    assert resp_cfg.json()["delivered"] is True
    assert resp_cfg.json()["status_code"] == 204

    monkeypatch.setenv("PLATE_VISION_WEBHOOK_URL", "https://hooks.env.internal/plates")
    monkeypatch.setenv("PLATE_VISION_WEBHOOK_SECRET", "env-secret")
    app_env = create_app()
    client_env = AsgiTestClient(app_env)
    resp_env = client_env.post(
        "/v1/webhooks/test",
        json={"plate_text": "06ENV70", "country_code": "TR", "note": "env"},
    )
    assert resp_env.status_code == 200
    assert resp_env.json()["endpoint_url"] == "https://hooks.env.internal/plates"

    deliveries = client_env.get("/v1/webhooks/deliveries")
    assert deliveries.status_code == 200
    assert deliveries.json()["total_dispatched"] == 1
    assert len(sent_calls) == 2
