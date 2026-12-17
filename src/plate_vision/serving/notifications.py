from __future__ import annotations

import json
import os
import smtplib
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections import deque
from email.message import EmailMessage
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from collections.abc import Callable

NotificationChannel = Literal["telegram", "email"]


class NotificationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    telegram_enabled: bool = False
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    email_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_to: str = ""
    smtp_use_tls: bool = True


class NotificationConfigPublic(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    telegram_enabled: bool
    has_telegram_token: bool
    telegram_chat_id: str
    email_enabled: bool
    smtp_host: str
    smtp_port: int
    smtp_username: str
    has_smtp_password: bool
    smtp_from: str
    smtp_to: str
    smtp_use_tls: bool


class NotificationDeliveryRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    delivery_id: str
    channel: NotificationChannel
    event_type: str
    title: str
    message: str
    success: bool
    detail: str
    timestamp_epoch_ms: int


def _default_telegram_transport(bot_token: str, chat_id: str, text: str) -> None:
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=8.0) as resp:
        status = int(getattr(resp, "status", 200))
        if status >= 400:
            raise RuntimeError(f"Telegram API returned HTTP {status}")


def _default_smtp_transport(cfg: NotificationConfig, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg.smtp_from or cfg.smtp_username or "plate-vision@localhost"
    msg["To"] = cfg.smtp_to
    msg.set_content(body)
    with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=10.0) as client:
        if cfg.smtp_use_tls:
            client.starttls()
        if cfg.smtp_username and cfg.smtp_password:
            client.login(cfg.smtp_username, cfg.smtp_password)
        client.send_message(msg)


def _bool_env(name: str, *, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    return default


class AlertNotificationDispatcher:
    """Thread-safe Telegram Bot and SMTP Email notification dispatcher."""

    def __init__(
        self,
        config: NotificationConfig | None = None,
        *,
        telegram_transport: Callable[[str, str, str], None] | None = None,
        smtp_transport: Callable[[NotificationConfig, str, str], None] | None = None,
        max_history: int = 200,
    ) -> None:
        self._config = config if config is not None else NotificationConfig()
        self._telegram_transport = (
            telegram_transport if telegram_transport is not None else _default_telegram_transport
        )
        self._smtp_transport = (
            smtp_transport if smtp_transport is not None else _default_smtp_transport
        )
        self._deliveries: deque[NotificationDeliveryRecord] = deque(maxlen=max_history)
        self._lock = threading.Lock()

    @classmethod
    def from_env(cls) -> AlertNotificationDispatcher:
        tg_token = os.environ.get("PLATE_VISION_TELEGRAM_BOT_TOKEN", "").strip()
        tg_chat = os.environ.get("PLATE_VISION_TELEGRAM_CHAT_ID", "").strip()
        smtp_host = os.environ.get("PLATE_VISION_SMTP_HOST", "").strip()
        raw_port = os.environ.get("PLATE_VISION_SMTP_PORT", "").strip()
        smtp_port = int(raw_port) if raw_port.isdigit() and 1 <= int(raw_port) <= 65535 else 587
        smtp_user = os.environ.get("PLATE_VISION_SMTP_USERNAME", "").strip()
        smtp_pass = os.environ.get("PLATE_VISION_SMTP_PASSWORD", "").strip()
        smtp_from = os.environ.get("PLATE_VISION_SMTP_FROM", "").strip()
        smtp_to = os.environ.get("PLATE_VISION_SMTP_TO", "").strip()
        smtp_tls = _bool_env("PLATE_VISION_SMTP_USE_TLS", default=True)
        cfg = NotificationConfig(
            telegram_enabled=bool(tg_token and tg_chat),
            telegram_bot_token=tg_token,
            telegram_chat_id=tg_chat,
            email_enabled=bool(smtp_host and smtp_to),
            smtp_host=smtp_host,
            smtp_port=smtp_port,
            smtp_username=smtp_user,
            smtp_password=smtp_pass,
            smtp_from=smtp_from,
            smtp_to=smtp_to,
            smtp_use_tls=smtp_tls,
        )
        return cls(config=cfg)

    def public_config(self) -> NotificationConfigPublic:
        with self._lock:
            cfg = self._config
        return NotificationConfigPublic(
            telegram_enabled=cfg.telegram_enabled,
            has_telegram_token=bool(cfg.telegram_bot_token),
            telegram_chat_id=cfg.telegram_chat_id,
            email_enabled=cfg.email_enabled,
            smtp_host=cfg.smtp_host,
            smtp_port=cfg.smtp_port,
            smtp_username=cfg.smtp_username,
            has_smtp_password=bool(cfg.smtp_password),
            smtp_from=cfg.smtp_from,
            smtp_to=cfg.smtp_to,
            smtp_use_tls=cfg.smtp_use_tls,
        )

    def update_config(
        self,
        *,
        telegram_enabled: bool,
        telegram_bot_token: str | None = None,
        telegram_chat_id: str = "",
        email_enabled: bool = False,
        smtp_host: str = "",
        smtp_port: int = 587,
        smtp_username: str = "",
        smtp_password: str | None = None,
        smtp_from: str = "",
        smtp_to: str = "",
        smtp_use_tls: bool = True,
    ) -> NotificationConfigPublic:
        with self._lock:
            prev = self._config
            new_tg_token = (
                telegram_bot_token.strip()
                if telegram_bot_token is not None and telegram_bot_token.strip()
                else prev.telegram_bot_token
            )
            new_smtp_pass = (
                smtp_password.strip()
                if smtp_password is not None and smtp_password.strip()
                else prev.smtp_password
            )
            self._config = NotificationConfig(
                telegram_enabled=telegram_enabled,
                telegram_bot_token=new_tg_token,
                telegram_chat_id=telegram_chat_id.strip(),
                email_enabled=email_enabled,
                smtp_host=smtp_host.strip(),
                smtp_port=smtp_port,
                smtp_username=smtp_username.strip(),
                smtp_password=new_smtp_pass,
                smtp_from=smtp_from.strip(),
                smtp_to=smtp_to.strip(),
                smtp_use_tls=smtp_use_tls,
            )
        return self.public_config()

    def dispatch_alert(
        self,
        event_type: str,
        title: str,
        message: str,
    ) -> tuple[NotificationDeliveryRecord, ...]:
        with self._lock:
            cfg = self._config
        records: list[NotificationDeliveryRecord] = []
        now_ms = int(time.time() * 1000)

        if cfg.telegram_enabled and cfg.telegram_bot_token and cfg.telegram_chat_id:
            text_body = f"{title}\n{message}"
            ok = True
            detail = f"Sent to Telegram chat {cfg.telegram_chat_id}"
            try:
                self._telegram_transport(cfg.telegram_bot_token, cfg.telegram_chat_id, text_body)
            except Exception as exc:
                ok = False
                detail = str(exc)
            records.append(
                NotificationDeliveryRecord(
                    delivery_id=f"ntf-{uuid.uuid4().hex[:10]}",
                    channel="telegram",
                    event_type=event_type,
                    title=title,
                    message=message,
                    success=ok,
                    detail=detail,
                    timestamp_epoch_ms=now_ms,
                )
            )

        if cfg.email_enabled and cfg.smtp_host and cfg.smtp_to:
            ok = True
            detail = f"Sent SMTP email to {cfg.smtp_to}"
            try:
                self._smtp_transport(cfg, title, message)
            except Exception as exc:
                ok = False
                detail = str(exc)
            records.append(
                NotificationDeliveryRecord(
                    delivery_id=f"ntf-{uuid.uuid4().hex[:10]}",
                    channel="email",
                    event_type=event_type,
                    title=title,
                    message=message,
                    success=ok,
                    detail=detail,
                    timestamp_epoch_ms=now_ms,
                )
            )

        if records:
            with self._lock:
                for rec in records:
                    self._deliveries.append(rec)
        return tuple(records)

    def send_test(
        self, message: str = "Plate-Vision test alert"
    ) -> tuple[NotificationDeliveryRecord, ...]:
        return self.dispatch_alert(
            "test_notification",
            "Plate-Vision Test Bildirimi",
            message,
        )

    def recent_deliveries(self, limit: int = 50) -> tuple[NotificationDeliveryRecord, ...]:
        clamped = max(1, min(limit, 200))
        with self._lock:
            items = list(reversed(self._deliveries))
        return tuple(items[:clamped])


__all__ = [
    "AlertNotificationDispatcher",
    "NotificationChannel",
    "NotificationConfig",
    "NotificationConfigPublic",
    "NotificationDeliveryRecord",
]
