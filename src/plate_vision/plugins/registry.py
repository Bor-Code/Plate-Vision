import json
import sqlite3
import threading
import time
from collections import deque
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

PluginEventType = Literal[
    "plate_detected",
    "parking_entry",
    "parking_exit",
    "watchlist_hit",
    "shift_closed",
    "anomaly_alert",
    "test_notification",
]


class PluginMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plugin_id: str
    name: str
    version: str
    description: str
    enabled: bool
    config: dict[str, Any]
    execution_count: int = Field(default=0, ge=0)
    last_status: str = "idle"
    last_message: str = ""


class PluginExecutionLog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    log_id: int = Field(ge=1)
    timestamp_epoch_ms: int = Field(ge=0)
    plugin_id: str
    event_type: PluginEventType
    ok: bool
    message: str


@runtime_checkable
class PlateVisionPlugin(Protocol):
    plugin_id: str
    name: str
    version: str
    description: str
    default_enabled: bool

    def default_config(self) -> dict[str, Any]: ...

    def handle_event(
        self,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
        config: Mapping[str, Any],
    ) -> str | None: ...


class AuditTagPlugin:
    """Built-in plugin that tags lifecycle events with configurable audit markers."""

    plugin_id = "audit_tagger"
    name = "Audit Tag & Event Tracer"
    version = "1.0.0"
    description = "Tags ANPR and barrier lifecycle events for compliance and quick trace logs."
    default_enabled = True

    def default_config(self) -> dict[str, Any]:
        return {
            "tag_prefix": "PV",
            "track_events": [
                "plate_detected",
                "parking_entry",
                "parking_exit",
                "watchlist_hit",
                "shift_closed",
                "anomaly_alert",
            ],
        }

    def handle_event(
        self,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
        config: Mapping[str, Any],
    ) -> str | None:
        raw_events = config.get("track_events")
        allowed = (
            {str(item) for item in raw_events}
            if isinstance(raw_events, list)
            else set(self.default_config()["track_events"])
        )
        if event_type != "test_notification" and event_type not in allowed:
            return None
        prefix = str(config.get("tag_prefix") or "PV").strip() or "PV"
        plate = str(payload.get("plate_text") or payload.get("shift_id") or "-")
        return f"[{prefix}:{event_type}] tagged {plate}"


class _PluginSlot:
    def __init__(self, plugin: PlateVisionPlugin, enabled: bool, config: dict[str, Any]) -> None:
        self.plugin = plugin
        self.enabled = enabled
        self.config = config
        self.execution_count = 0
        self.last_status = "idle"
        self.last_message = ""

    def to_metadata(self) -> PluginMetadata:
        return PluginMetadata(
            plugin_id=self.plugin.plugin_id,
            name=self.plugin.name,
            version=self.plugin.version,
            description=self.plugin.description,
            enabled=self.enabled,
            config=dict(self.config),
            execution_count=self.execution_count,
            last_status=self.last_status,
            last_message=self.last_message,
        )


class PluginManager:
    """Thread-safe registry, state store, and event dispatcher for Plate-Vision plugins."""

    def __init__(self, db_path: str | Path | None = None, *, max_logs: int = 200) -> None:
        self._lock = threading.RLock()
        self._slots: dict[str, _PluginSlot] = {}
        self._logs: deque[PluginExecutionLog] = deque(maxlen=max(10, int(max_logs)))
        self._next_log_id = 1
        self._db_path: Path | None = Path(db_path) if db_path is not None else None
        if self._db_path is not None:
            self._init_db()

    def _connect(self) -> sqlite3.Connection:
        assert self._db_path is not None
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(str(self._db_path), check_same_thread=False)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS plugin_states (
                    plugin_id TEXT PRIMARY KEY,
                    enabled INTEGER NOT NULL,
                    config_json TEXT NOT NULL,
                    updated_epoch_ms INTEGER NOT NULL
                )
                """
            )
            conn.commit()

    def _load_persisted_state(self, plugin_id: str) -> tuple[bool, dict[str, Any]] | None:
        if self._db_path is None:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT enabled, config_json FROM plugin_states WHERE plugin_id = ?",
                (plugin_id,),
            ).fetchone()
        if row is None:
            return None
        enabled = bool(int(row[0]))
        try:
            loaded = json.loads(str(row[1]))
            cfg = dict(loaded) if isinstance(loaded, dict) else {}
        except ValueError:
            cfg = {}
        return enabled, cfg

    def _persist_slot(self, plugin_id: str, slot: _PluginSlot) -> None:
        if self._db_path is None:
            return
        now_ms = int(time.time() * 1000)
        payload = json.dumps(slot.config, sort_keys=True)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO plugin_states (plugin_id, enabled, config_json, updated_epoch_ms)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(plugin_id) DO UPDATE SET
                    enabled = excluded.enabled,
                    config_json = excluded.config_json,
                    updated_epoch_ms = excluded.updated_epoch_ms
                """,
                (plugin_id, 1 if slot.enabled else 0, payload, now_ms),
            )
            conn.commit()

    def register(self, plugin: PlateVisionPlugin) -> PluginMetadata:
        with self._lock:
            default_cfg = dict(plugin.default_config())
            enabled = bool(plugin.default_enabled)
            persisted = self._load_persisted_state(plugin.plugin_id)
            if persisted is not None:
                enabled = persisted[0]
                merged_cfg = dict(default_cfg)
                merged_cfg.update(persisted[1])
                default_cfg = merged_cfg
            slot = _PluginSlot(plugin=plugin, enabled=enabled, config=default_cfg)
            self._slots[plugin.plugin_id] = slot
            self._persist_slot(plugin.plugin_id, slot)
            return slot.to_metadata()

    def _require_slot(self, plugin_id: str) -> _PluginSlot:
        slot = self._slots.get(plugin_id)
        if slot is None:
            raise InvalidInputError(
                f"Unknown plugin_id: {plugin_id}",
                details={"plugin_id": plugin_id},
            )
        return slot

    def get_plugin_instance(self, plugin_id: str) -> PlateVisionPlugin | None:
        with self._lock:
            slot = self._slots.get(plugin_id)
            return slot.plugin if slot is not None else None

    def list_plugins(self) -> tuple[PluginMetadata, ...]:
        with self._lock:
            return tuple(slot.to_metadata() for slot in self._slots.values())

    def get_plugin(self, plugin_id: str) -> PluginMetadata:
        with self._lock:
            return self._require_slot(plugin_id).to_metadata()

    def set_enabled(self, plugin_id: str, enabled: bool) -> PluginMetadata:
        with self._lock:
            slot = self._require_slot(plugin_id)
            slot.enabled = bool(enabled)
            slot.last_status = "enabled" if slot.enabled else "disabled"
            self._persist_slot(plugin_id, slot)
            return slot.to_metadata()

    def update_config(self, plugin_id: str, config: Mapping[str, Any]) -> PluginMetadata:
        with self._lock:
            slot = self._require_slot(plugin_id)
            merged = dict(slot.config)
            merged.update(dict(config))
            slot.config = merged
            slot.last_status = "configured"
            self._persist_slot(plugin_id, slot)
            return slot.to_metadata()

    def _execute_slot(
        self,
        slot: _PluginSlot,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
    ) -> PluginExecutionLog | None:
        try:
            message = slot.plugin.handle_event(event_type, payload, dict(slot.config))
        except Exception as exc:
            slot.execution_count += 1
            slot.last_status = "error"
            slot.last_message = str(exc)
            entry = PluginExecutionLog(
                log_id=self._next_log_id,
                timestamp_epoch_ms=int(time.time() * 1000),
                plugin_id=slot.plugin.plugin_id,
                event_type=event_type,
                ok=False,
                message=str(exc),
            )
            self._next_log_id += 1
            self._logs.append(entry)
            return entry

        if message is None:
            return None

        slot.execution_count += 1
        slot.last_status = "ok"
        slot.last_message = message
        entry = PluginExecutionLog(
            log_id=self._next_log_id,
            timestamp_epoch_ms=int(time.time() * 1000),
            plugin_id=slot.plugin.plugin_id,
            event_type=event_type,
            ok=True,
            message=message,
        )
        self._next_log_id += 1
        self._logs.append(entry)
        return entry

    def dispatch(
        self,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
    ) -> tuple[PluginExecutionLog, ...]:
        with self._lock:
            results: list[PluginExecutionLog] = []
            for slot in list(self._slots.values()):
                if not slot.enabled:
                    continue
                entry = self._execute_slot(slot, event_type, payload)
                if entry is not None:
                    results.append(entry)
            return tuple(results)

    def test_plugin(
        self,
        plugin_id: str,
        *,
        message: str = "Test notification from Plate-Vision",
    ) -> PluginExecutionLog:
        with self._lock:
            slot = self._require_slot(plugin_id)
            entry = self._execute_slot(
                slot,
                "test_notification",
                {"message": message},
            )
            if entry is not None:
                return entry
            synthetic = PluginExecutionLog(
                log_id=self._next_log_id,
                timestamp_epoch_ms=int(time.time() * 1000),
                plugin_id=plugin_id,
                event_type="test_notification",
                ok=True,
                message="Test completed (no output)",
            )
            self._next_log_id += 1
            self._logs.append(synthetic)
            return synthetic

    def recent_logs(self, limit: int = 30) -> tuple[PluginExecutionLog, ...]:
        bounded = max(1, int(limit))
        with self._lock:
            return tuple(list(self._logs)[-bounded:])


def create_default_plugin_manager(db_path: str | Path | None = None) -> PluginManager:
    from plate_vision.plugins.gate_rules import CustomGateRulesPlugin
    from plate_vision.plugins.loyalty import LoyaltyVipPlugin
    from plate_vision.plugins.maintenance import ScheduledDigestPlugin
    from plate_vision.plugins.notifications import (
        DiscordWebhookPlugin,
        SlackWebhookPlugin,
        TelegramAlertPlugin,
    )

    manager = PluginManager(db_path=db_path)
    manager.register(AuditTagPlugin())
    manager.register(TelegramAlertPlugin())
    manager.register(DiscordWebhookPlugin())
    manager.register(SlackWebhookPlugin())
    manager.register(LoyaltyVipPlugin())
    manager.register(CustomGateRulesPlugin(db_path=db_path))
    manager.register(ScheduledDigestPlugin())
    return manager


__all__ = [
    "AuditTagPlugin",
    "PlateVisionPlugin",
    "PluginEventType",
    "PluginExecutionLog",
    "PluginManager",
    "PluginMetadata",
    "create_default_plugin_manager",
]
