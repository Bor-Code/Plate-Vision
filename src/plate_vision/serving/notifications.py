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

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from collections.abc import Callable

    from plate_vision.db.engine import DatabaseEngine

NotificationChannel = Literal["telegram", "email"]
DEFAULT_NOTIFICATION_TEMPLATE = "[{event_type}] {title}\n{message}"


def render_notification_template(
    template: str,
    *,
    event_type: str,
    title: str,
    message: str,
) -> str:
    clean = template.strip() or DEFAULT_NOTIFICATION_TEMPLATE
    return (
        clean.replace("{event_type}", event_type)
        .replace("{title}", title)
        .replace("{message}", message)
    )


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
    message_template: str = DEFAULT_NOTIFICATION_TEMPLATE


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
    message_template: str = DEFAULT_NOTIFICATION_TEMPLATE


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
        engine: DatabaseEngine | None = None,
    ) -> None:
        self._config = config if config is not None else NotificationConfig()
        self._telegram_transport = (
            telegram_transport if telegram_transport is not None else _default_telegram_transport
        )
        self._smtp_transport = (
            smtp_transport if smtp_transport is not None else _default_smtp_transport
        )
        self._engine = engine
        self._max_history = max(1, max_history)
        self._deliveries: deque[NotificationDeliveryRecord] = deque(maxlen=self._max_history)
        self._lock = threading.Lock()
        if self._engine is not None:
            self._init_and_load_db()

    def _init_and_load_db(self) -> None:
        assert self._engine is not None
        with self._engine.connection() as conn:
            conn.execute(
                self._engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS notification_deliveries ("
                    "delivery_id TEXT PRIMARY KEY, "
                    "channel TEXT NOT NULL, "
                    "event_type TEXT NOT NULL, "
                    "title TEXT NOT NULL, "
                    "message TEXT NOT NULL, "
                    "success INTEGER NOT NULL, "
                    "detail TEXT NOT NULL, "
                    "timestamp_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self._engine.adapt_ddl(
                    "CREATE INDEX IF NOT EXISTS idx_notif_deliveries_ts "
                    "ON notification_deliveries (timestamp_epoch_ms DESC);"
                )
            )
            rows = conn.execute(
                self._engine.adapt_sql(
                    "SELECT delivery_id, channel, event_type, title, message, "
                    "success, detail, timestamp_epoch_ms "
                    "FROM notification_deliveries "
                    "ORDER BY timestamp_epoch_ms DESC LIMIT ?;"
                ),
                (self._max_history,),
            ).fetchall()
            conn.commit()
        for row in reversed(rows):
            channel_val: NotificationChannel = "email" if str(row[1]) == "email" else "telegram"
            self._deliveries.append(
                NotificationDeliveryRecord(
                    delivery_id=str(row[0]),
                    channel=channel_val,
                    event_type=str(row[2]),
                    title=str(row[3]),
                    message=str(row[4]),
                    success=bool(row[5]),
                    detail=str(row[6]),
                    timestamp_epoch_ms=int(row[7]),
                )
            )

    def _persist_delivery(self, record: NotificationDeliveryRecord) -> None:
        if self._engine is None:
            return
        with self._engine.connection() as conn:
            conn.execute(
                self._engine.adapt_sql(
                    "INSERT INTO notification_deliveries "
                    "(delivery_id, channel, event_type, title, message, "
                    "success, detail, timestamp_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?);"
                ),
                (
                    record.delivery_id,
                    record.channel,
                    record.event_type,
                    record.title,
                    record.message,
                    1 if record.success else 0,
                    record.detail,
                    record.timestamp_epoch_ms,
                ),
            )
            conn.commit()

    @classmethod
    def from_env(cls, *, engine: DatabaseEngine | None = None) -> AlertNotificationDispatcher:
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
            message_template=(
                os.environ.get("PLATE_VISION_NOTIFICATION_TEMPLATE", "").strip()
                or DEFAULT_NOTIFICATION_TEMPLATE
            ),
        )
        return cls(config=cfg, engine=engine)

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
            message_template=cfg.message_template,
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
        message_template: str | None = None,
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
            new_template = (
                message_template.strip()
                if message_template is not None and message_template.strip()
                else prev.message_template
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
                message_template=new_template,
            )
        return self.public_config()

    def _deliver_single(
        self,
        cfg: NotificationConfig,
        *,
        channel: NotificationChannel,
        event_type: str,
        title: str,
        message: str,
        now_ms: int,
    ) -> NotificationDeliveryRecord:
        rendered = render_notification_template(
            cfg.message_template,
            event_type=event_type,
            title=title,
            message=message,
        )
        ok = True
        if channel == "telegram":
            detail = f"Sent to Telegram chat {cfg.telegram_chat_id}"
            try:
                self._telegram_transport(cfg.telegram_bot_token, cfg.telegram_chat_id, rendered)
            except Exception as exc:
                ok = False
                detail = str(exc)
        else:
            detail = f"Sent SMTP email to {cfg.smtp_to}"
            email_body = (
                rendered
                if cfg.message_template.strip()
                and cfg.message_template.strip() != DEFAULT_NOTIFICATION_TEMPLATE
                else message
            )
            try:
                self._smtp_transport(cfg, title, email_body)
            except Exception as exc:
                ok = False
                detail = str(exc)
        return NotificationDeliveryRecord(
            delivery_id=f"ntf-{uuid.uuid4().hex[:10]}",
            channel=channel,
            event_type=event_type,
            title=title,
            message=message,
            success=ok,
            detail=detail,
            timestamp_epoch_ms=now_ms,
        )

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
            records.append(
                self._deliver_single(
                    cfg,
                    channel="telegram",
                    event_type=event_type,
                    title=title,
                    message=message,
                    now_ms=now_ms,
                )
            )

        if cfg.email_enabled and cfg.smtp_host and cfg.smtp_to:
            records.append(
                self._deliver_single(
                    cfg,
                    channel="email",
                    event_type=event_type,
                    title=title,
                    message=message,
                    now_ms=now_ms,
                )
            )

        if records:
            with self._lock:
                for rec in records:
                    self._deliveries.append(rec)
                    self._persist_delivery(rec)
        return tuple(records)

    def retry_delivery(self, delivery_id: str) -> NotificationDeliveryRecord:
        clean_id = delivery_id.strip()
        with self._lock:
            cfg = self._config
            original = next(
                (item for item in self._deliveries if item.delivery_id == clean_id),
                None,
            )
        if original is None:
            raise InvalidInputError(
                f"Unknown notification delivery: {clean_id}",
                details={"delivery_id": clean_id},
            )
        if original.channel == "telegram" and (
            not cfg.telegram_bot_token or not cfg.telegram_chat_id
        ):
            raise InvalidInputError("Telegram channel is not configured for retry")
        if original.channel == "email" and (not cfg.smtp_host or not cfg.smtp_to):
            raise InvalidInputError("SMTP email channel is not configured for retry")
        retried = self._deliver_single(
            cfg,
            channel=original.channel,
            event_type=original.event_type,
            title=original.title,
            message=original.message,
            now_ms=int(time.time() * 1000),
        )
        with self._lock:
            self._deliveries.append(retried)
            self._persist_delivery(retried)
        return retried

    def send_test(
        self, message: str = "Plate-Vision test alert"
    ) -> tuple[NotificationDeliveryRecord, ...]:
        return self.dispatch_alert(
            "test_notification",
            "Plate-Vision Test Bildirimi",
            message,
        )

    def recent_deliveries(
        self,
        limit: int = 50,
        *,
        failed_only: bool = False,
    ) -> tuple[NotificationDeliveryRecord, ...]:
        clamped = max(1, min(limit, 200))
        with self._lock:
            items = list(reversed(self._deliveries))
        if failed_only:
            items = [item for item in items if not item.success]
        return tuple(items[:clamped])


__all__ = [
    "DEFAULT_NOTIFICATION_TEMPLATE",
    "AlertNotificationDispatcher",
    "NotificationChannel",
    "NotificationConfig",
    "NotificationConfigPublic",
    "NotificationDeliveryRecord",
    "render_notification_template",
]
