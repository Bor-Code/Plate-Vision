import json
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from plate_vision.plugins.registry import PluginEventType

HttpPostSender = Callable[[str, Mapping[str, Any], float], tuple[bool, str]]

DEFAULT_CHANNEL_EVENTS = [
    "watchlist_hit",
    "anomaly_alert",
    "shift_closed",
    "test_notification",
]


def _default_http_json_post(
    url: str,
    body: Mapping[str, Any],
    timeout_seconds: float,
) -> tuple[bool, str]:
    raw = json.dumps(dict(body)).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=raw,
        headers={"Content-Type": "application/json", "User-Agent": "Plate-Vision/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=max(0.5, float(timeout_seconds))) as resp:
            status = int(getattr(resp, "status", 200))
            return 200 <= status < 300, f"HTTP {status}"
    except urllib.error.HTTPError as exc:
        return False, f"HTTP {exc.code}: {exc.reason}"
    except (OSError, ValueError) as exc:
        return False, str(exc)


def _format_channel_message(event_type: PluginEventType, payload: Mapping[str, Any]) -> str:
    plate = str(payload.get("plate_text") or "").strip()
    custom_msg = str(payload.get("message") or "").strip()
    if custom_msg:
        return f"[Plate-Vision:{event_type}] {custom_msg}"
    if plate:
        cats = payload.get("categories")
        cat_txt = f" ({', '.join(str(c) for c in cats)})" if isinstance(cats, list) and cats else ""
        return f"[Plate-Vision:{event_type}] {plate}{cat_txt}"
    summary = str(payload.get("summary") or payload.get("shift_id") or "event")
    return f"[Plate-Vision:{event_type}] {summary}"


def _event_subscribed(event_type: PluginEventType, config: Mapping[str, Any]) -> bool:
    if event_type == "test_notification":
        return True
    raw = config.get("events")
    allowed = {str(item) for item in raw} if isinstance(raw, list) else set(DEFAULT_CHANNEL_EVENTS)
    return event_type in allowed


class TelegramAlertPlugin:
    """Dispatches watchlist, anomaly, and shift notifications to a Telegram Bot chat."""

    plugin_id = "telegram_alerts"
    name = "Telegram Bot Alerts"
    version = "1.0.0"
    description = "Sends real-time watchlist and anomaly alerts to a Telegram chat via Bot API."
    default_enabled = False

    def __init__(self, sender: HttpPostSender | None = None) -> None:
        self._sender: HttpPostSender = sender or _default_http_json_post

    def default_config(self) -> dict[str, Any]:
        return {
            "bot_token": "",
            "chat_id": "",
            "dry_run": True,
            "timeout_seconds": 3.0,
            "events": list(DEFAULT_CHANNEL_EVENTS),
        }

    def handle_event(
        self,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
        config: Mapping[str, Any],
    ) -> str | None:
        if not _event_subscribed(event_type, config):
            return None
        text = _format_channel_message(event_type, payload)
        chat_id = str(config.get("chat_id") or "").strip() or "dry-run-chat"
        if bool(config.get("dry_run", True)):
            return f"Telegram dry-run ({chat_id}): {text}"
        bot_token = str(config.get("bot_token") or "").strip()
        raw_chat = str(config.get("chat_id") or "").strip()
        if not bot_token or not raw_chat:
            raise ValueError("Telegram live mode requires non-empty bot_token and chat_id.")
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        ok, detail = self._sender(
            url,
            {"chat_id": raw_chat, "text": text},
            float(config.get("timeout_seconds") or 3.0),
        )
        if not ok:
            raise RuntimeError(f"Telegram send failed: {detail}")
        return f"Telegram sent ({detail}) to {raw_chat}"


class DiscordWebhookPlugin:
    """Dispatches ANPR alerts and shift summaries to a Discord webhook."""

    plugin_id = "discord_webhook"
    name = "Discord Webhook"
    version = "1.0.0"
    description = "Posts Plate-Vision watchlist and anomaly events to a Discord channel webhook."
    default_enabled = False

    def __init__(self, sender: HttpPostSender | None = None) -> None:
        self._sender: HttpPostSender = sender or _default_http_json_post

    def default_config(self) -> dict[str, Any]:
        return {
            "webhook_url": "",
            "username": "Plate-Vision Bot",
            "dry_run": True,
            "timeout_seconds": 3.0,
            "events": list(DEFAULT_CHANNEL_EVENTS),
        }

    def handle_event(
        self,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
        config: Mapping[str, Any],
    ) -> str | None:
        if not _event_subscribed(event_type, config):
            return None
        content = _format_channel_message(event_type, payload)
        if bool(config.get("dry_run", True)):
            return f"Discord dry-run: {content}"
        url = str(config.get("webhook_url") or "").strip()
        if not url.startswith(("http://", "https://")):
            raise ValueError("Discord live mode requires a valid http(s) webhook_url.")
        username = str(config.get("username") or "Plate-Vision Bot").strip()
        ok, detail = self._sender(
            url,
            {"username": username, "content": content},
            float(config.get("timeout_seconds") or 3.0),
        )
        if not ok:
            raise RuntimeError(f"Discord send failed: {detail}")
        return f"Discord sent ({detail})"


class SlackWebhookPlugin:
    """Dispatches ANPR alerts and shift summaries to a Slack Incoming Webhook."""

    plugin_id = "slack_webhook"
    name = "Slack Incoming Webhook"
    version = "1.0.0"
    description = "Delivers high-priority watchlist, anomaly, and Z-report notices to Slack."
    default_enabled = False

    def __init__(self, sender: HttpPostSender | None = None) -> None:
        self._sender: HttpPostSender = sender or _default_http_json_post

    def default_config(self) -> dict[str, Any]:
        return {
            "webhook_url": "",
            "channel": "#security-alerts",
            "dry_run": True,
            "timeout_seconds": 3.0,
            "events": list(DEFAULT_CHANNEL_EVENTS),
        }

    def handle_event(
        self,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
        config: Mapping[str, Any],
    ) -> str | None:
        if not _event_subscribed(event_type, config):
            return None
        text = _format_channel_message(event_type, payload)
        channel = str(config.get("channel") or "#security-alerts").strip()
        if bool(config.get("dry_run", True)):
            return f"Slack dry-run ({channel}): {text}"
        url = str(config.get("webhook_url") or "").strip()
        if not url.startswith(("http://", "https://")):
            raise ValueError("Slack live mode requires a valid http(s) webhook_url.")
        ok, detail = self._sender(
            url,
            {"channel": channel, "text": text},
            float(config.get("timeout_seconds") or 3.0),
        )
        if not ok:
            raise RuntimeError(f"Slack send failed: {detail}")
        return f"Slack sent ({detail}) to {channel}"


__all__ = [
    "DEFAULT_CHANNEL_EVENTS",
    "DiscordWebhookPlugin",
    "HttpPostSender",
    "SlackWebhookPlugin",
    "TelegramAlertPlugin",
]
