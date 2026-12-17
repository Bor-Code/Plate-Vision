import smtplib
import urllib.request
from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.auth import is_admin_only_path
from plate_vision.serving.notifications import AlertNotificationDispatcher, NotificationConfig


def _login_headers(client: AsgiTestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_telegram_and_smtp_dispatcher_env_masking_and_transports(monkeypatch: Any) -> None:
    monkeypatch.setenv("PLATE_VISION_TELEGRAM_BOT_TOKEN", "bot-secret-123")
    monkeypatch.setenv("PLATE_VISION_TELEGRAM_CHAT_ID", "99887766")
    monkeypatch.setenv("PLATE_VISION_SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("PLATE_VISION_SMTP_PORT", "587")
    monkeypatch.setenv("PLATE_VISION_SMTP_USERNAME", "alerts@example.com")
    monkeypatch.setenv("PLATE_VISION_SMTP_PASSWORD", "smtp-secret-456")
    monkeypatch.setenv("PLATE_VISION_SMTP_TO", "sec@example.com")

    env_dispatcher = AlertNotificationDispatcher.from_env()
    pub = env_dispatcher.public_config()
    assert pub.telegram_enabled is True
    assert pub.has_telegram_token is True
    assert pub.email_enabled is True
    assert pub.has_smtp_password is True
    assert "bot-secret-123" not in pub.model_dump_json()
    assert "smtp-secret-456" not in pub.model_dump_json()

    tg_sent: list[tuple[str, str, str]] = []
    mail_sent: list[tuple[str, str]] = []
    dispatcher = AlertNotificationDispatcher(
        NotificationConfig(
            telegram_enabled=True,
            telegram_bot_token="tg-tok",
            telegram_chat_id="chat-1",
            email_enabled=True,
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_username="sender@example.com",
            smtp_password="pw",
            smtp_to="admin@example.com",
        ),
        telegram_transport=lambda tok, cid, txt: tg_sent.append((tok, cid, txt)),
        smtp_transport=lambda _cfg, subj, body: mail_sent.append((subj, body)),
    )
    deliveries = dispatcher.send_test("Hello alert")
    assert len(deliveries) == 2
    assert all(d.success for d in deliveries)
    assert len(tg_sent) == 1
    assert tg_sent[0][1] == "chat-1"
    assert len(mail_sent) == 1
    assert mail_sent[0][1] == "Hello alert"


def test_notifications_admin_api_secret_masking_and_auto_alerts(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "auth.db"))
    monkeypatch.setenv("PLATE_VISION_ADMIN_USERNAME", "admin")
    monkeypatch.setenv("PLATE_VISION_ADMIN_PASSWORD", "admin-pass")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_USERNAME", "operator")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_PASSWORD", "operator-pass")

    tg_requests: list[str] = []
    smtp_messages: list[str] = []

    class _FakeResp:
        status = 200

        def __enter__(self) -> "_FakeResp":
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

    def _fake_urlopen(req: Any, timeout: float = 8.0) -> _FakeResp:
        _ = timeout
        tg_requests.append(str(req.full_url))
        return _FakeResp()

    class _FakeSmtp:
        def __init__(self, host: str, port: int, timeout: float = 10.0) -> None:
            _ = (host, port, timeout)

        def __enter__(self) -> "_FakeSmtp":
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

        def starttls(self) -> None:
            return None

        def login(self, user: str, pwd: str) -> None:
            _ = (user, pwd)

        def send_message(self, msg: Any) -> None:
            smtp_messages.append(str(msg["Subject"]))

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)
    monkeypatch.setattr(smtplib, "SMTP", _FakeSmtp)

    assert is_admin_only_path("/v1/admin/notifications/status", "GET") is True
    assert is_admin_only_path("/v1/admin/notifications/config", "POST") is True

    client = AsgiTestClient(create_app())
    admin_headers = _login_headers(client, "admin", "admin-pass")
    op_headers = _login_headers(client, "operator", "operator-pass")

    assert client.get("/v1/admin/notifications/status", headers=op_headers).status_code == 403

    cfg_resp = client.post(
        "/v1/admin/notifications/config",
        headers=admin_headers,
        json={
            "telegram_enabled": True,
            "telegram_bot_token": "secret-tg-token",
            "telegram_chat_id": "123456",
            "email_enabled": True,
            "smtp_host": "smtp.example.com",
            "smtp_port": 587,
            "smtp_username": "bot@example.com",
            "smtp_password": "secret-smtp-password",
            "smtp_from": "bot@example.com",
            "smtp_to": "ops@example.com",
        },
    )
    assert cfg_resp.status_code == 200
    assert cfg_resp.json()["config"]["has_telegram_token"] is True
    assert cfg_resp.json()["config"]["has_smtp_password"] is True
    assert "secret-tg-token" not in cfg_resp.text
    assert "secret-smtp-password" not in cfg_resp.text

    keep_resp = client.post(
        "/v1/admin/notifications/config",
        headers=admin_headers,
        json={
            "telegram_enabled": True,
            "telegram_bot_token": None,
            "telegram_chat_id": "654321",
            "email_enabled": True,
            "smtp_host": "smtp.example.com",
            "smtp_port": 587,
            "smtp_username": "bot@example.com",
            "smtp_password": None,
            "smtp_from": "bot@example.com",
            "smtp_to": "ops@example.com",
        },
    )
    assert keep_resp.status_code == 200
    assert keep_resp.json()["config"]["has_telegram_token"] is True
    assert keep_resp.json()["config"]["telegram_chat_id"] == "654321"

    test_resp = client.post(
        "/v1/admin/notifications/test",
        headers=admin_headers,
        json={"message": "Canli test"},
    )
    assert test_resp.status_code == 200
    assert test_resp.json()["sent_count"] == 2
    assert all(item["success"] for item in test_resp.json()["deliveries"])

    add_wl = client.post(
        "/v1/watchlist/entry",
        headers=admin_headers,
        json={
            "plate_text": "34BAD999",
            "country_code": "TR",
            "category": "blocklist",
            "note": "Alert test",
        },
    )
    assert add_wl.status_code == 200

    wl_resp = client.post(
        "/v1/watchlist/check",
        headers=op_headers,
        json={"plate_text": "34BAD999", "country_code": "TR"},
    )
    assert wl_resp.status_code == 200
    assert wl_resp.json()["matched"] is True
    assert len(tg_requests) == 2
    assert len(smtp_messages) == 2

    status_after = client.get("/v1/admin/notifications/status", headers=admin_headers)
    assert status_after.status_code == 200
    assert status_after.json()["count"] == 4
