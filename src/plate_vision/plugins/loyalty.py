import threading
import time
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.plugins.registry import PluginEventType
from plate_vision.video.parking import ParkingLotManager


class LoyaltyPlateRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str
    visits: int = Field(ge=1)
    vip_unlocked: bool
    last_visit_epoch_ms: int = Field(ge=0)


class LoyaltySummaryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    threshold_visits: int = Field(ge=1)
    total_tracked_plates: int = Field(ge=0)
    auto_vip_count: int = Field(ge=0)
    records: tuple[LoyaltyPlateRecord, ...]


class LoyaltyVipPlugin:
    """Tracks frequent parking visitors and promotes loyal plates to VIP subscriptions."""

    plugin_id = "loyalty_vip"
    name = "Frequent Visitor Loyalty & Auto-VIP"
    version = "1.0.0"
    description = "Counts repeat parking visits and unlocks automatic VIP passes at threshold."
    default_enabled = True

    def __init__(self, parking: ParkingLotManager | None = None) -> None:
        self._lock = threading.RLock()
        self._parking: ParkingLotManager | None = parking
        self._counts: dict[str, int] = {}
        self._vip_plates: set[str] = set()
        self._last_visit_ms: dict[str, int] = {}

    def bind_parking(self, parking: ParkingLotManager) -> None:
        with self._lock:
            self._parking = parking

    def default_config(self) -> dict[str, Any]:
        return {
            "visit_threshold": 5,
            "auto_register_subscription": True,
            "vip_days": 30,
        }

    def handle_event(
        self,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
        config: Mapping[str, Any],
    ) -> str | None:
        if event_type == "test_notification":
            return "Loyalty tracker ready"
        if event_type != "parking_entry":
            return None
        raw_plate = str(payload.get("plate_text") or "").strip().upper()
        if len(raw_plate) < 2:
            return None
        country = str(payload.get("country_code") or "TR").strip().upper() or "TR"
        threshold = max(1, int(config.get("visit_threshold") or 5))
        vip_days = max(1, int(config.get("vip_days") or 30))
        auto_reg = bool(config.get("auto_register_subscription", True))
        raw_ts = payload.get("timestamp_ms")
        now_ms = int(raw_ts) if isinstance(raw_ts, int) and raw_ts > 0 else int(time.time() * 1000)

        with self._lock:
            visits = self._counts.get(raw_plate, 0) + 1
            self._counts[raw_plate] = visits
            self._last_visit_ms[raw_plate] = now_ms
            if visits >= threshold:
                newly_vip = raw_plate not in self._vip_plates
                self._vip_plates.add(raw_plate)
                if newly_vip and auto_reg and self._parking is not None:
                    base_ms = max(now_ms, int(time.time() * 1000))
                    valid_until = base_ms + vip_days * 86_400_000
                    self._parking.register_subscription(
                        plate_text=raw_plate,
                        country_code=country,
                        holder_name="Loyalty Auto-VIP",
                        plan_name="loyalty-vip",
                        valid_until_epoch_ms=valid_until,
                        free_parking=True,
                    )
                    return f"VIP unlocked for {raw_plate} ({visits}/{threshold} visits)"
            return f"Visit {visits}/{threshold} recorded for {raw_plate}"

    def summary(self, config: Mapping[str, Any] | None = None) -> LoyaltySummaryResponse:
        threshold = max(1, int((config or {}).get("visit_threshold") or 5))
        with self._lock:
            records = tuple(
                LoyaltyPlateRecord(
                    plate_text=plate,
                    visits=count,
                    vip_unlocked=(plate in self._vip_plates or count >= threshold),
                    last_visit_epoch_ms=self._last_visit_ms.get(plate, 0),
                )
                for plate, count in sorted(
                    self._counts.items(),
                    key=lambda item: (-item[1], item[0]),
                )
            )
            vip_total = sum(1 for r in records if r.vip_unlocked)
            return LoyaltySummaryResponse(
                threshold_visits=threshold,
                total_tracked_plates=len(records),
                auto_vip_count=vip_total,
                records=records,
            )


__all__ = [
    "LoyaltyPlateRecord",
    "LoyaltySummaryResponse",
    "LoyaltyVipPlugin",
]
