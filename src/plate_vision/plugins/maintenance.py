import threading
import time
import uuid
from collections import deque
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.plugins.registry import PluginEventType, PluginManager
from plate_vision.video.parking import ParkingLotManager
from plate_vision.video.reservations import ReservationManager

NOTIFICATION_PLUGIN_IDS: tuple[str, ...] = (
    "telegram_alerts",
    "discord_webhook",
    "slack_webhook",
)


class MaintenanceRunReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str
    timestamp_epoch_ms: int = Field(ge=0)
    purged_reservations: int = Field(ge=0)
    active_occupancy: int = Field(ge=0)
    total_revenue: float = Field(ge=0.0)
    digest_message: str
    dispatched_channels: tuple[str, ...]


class ScheduledDigestPlugin:
    """Cleanup & executive digest plugin that purges expired reservations and notifies channels."""

    plugin_id = "scheduled_digest"
    name = "Scheduled Cleanup & Executive Digest"
    version = "1.0.0"
    description = (
        "Purges expired parking reservations and dispatches occupancy/revenue digests "
        "to enabled Telegram, Discord, and Slack channels."
    )
    default_enabled = True

    def __init__(self, *, max_history: int = 50) -> None:
        self._lock = threading.RLock()
        self._history: deque[MaintenanceRunReport] = deque(maxlen=max(5, int(max_history)))

    def default_config(self) -> dict[str, Any]:
        return {
            "purge_expired_reservations": True,
            "notify_enabled_channels": True,
        }

    def handle_event(
        self,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
        config: Mapping[str, Any],
    ) -> str | None:
        del payload, config
        if event_type == "test_notification":
            return f"ScheduledDigest ready ({len(self._history)} runs recorded)"
        if event_type == "shift_closed":
            return "Shift closed digest noted by ScheduledDigestPlugin"
        return None

    def run_maintenance(
        self,
        *,
        parking: ParkingLotManager,
        reservations: ReservationManager,
        plugin_manager: PluginManager,
        now_epoch_ms: int | None = None,
    ) -> MaintenanceRunReport:
        now_ms = int(now_epoch_ms) if now_epoch_ms is not None else int(time.time() * 1000)
        cfg = plugin_manager.get_plugin(self.plugin_id).config
        purged = (
            reservations.purge_expired(now_epoch_ms=now_ms)
            if bool(cfg.get("purge_expired_reservations", True))
            else 0
        )
        occ = parking.occupancy_count
        rev = parking.total_revenue()
        digest = (
            f"Daily Digest: occupancy={occ}/{parking.capacity}, "
            f"revenue={rev:.2f} TRY, expired_reservations_purged={purged}"
        )
        dispatched: list[str] = []
        if bool(cfg.get("notify_enabled_channels", True)):
            for meta in plugin_manager.list_plugins():
                if meta.plugin_id in NOTIFICATION_PLUGIN_IDS and meta.enabled:
                    log = plugin_manager.test_plugin(meta.plugin_id, message=digest)
                    if log.ok:
                        dispatched.append(meta.plugin_id)

        report = MaintenanceRunReport(
            run_id=f"MNT-{uuid.uuid4().hex[:8]}".upper(),
            timestamp_epoch_ms=now_ms,
            purged_reservations=purged,
            active_occupancy=occ,
            total_revenue=rev,
            digest_message=digest,
            dispatched_channels=tuple(dispatched),
        )
        with self._lock:
            self._history.append(report)
        return report

    def history(self, *, limit: int = 20) -> tuple[MaintenanceRunReport, ...]:
        bounded = max(1, int(limit))
        with self._lock:
            return tuple(reversed(list(self._history)[-bounded:]))


__all__ = [
    "NOTIFICATION_PLUGIN_IDS",
    "MaintenanceRunReport",
    "ScheduledDigestPlugin",
]
