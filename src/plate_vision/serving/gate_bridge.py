import json
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from collections.abc import Callable
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError
from plate_vision.video.parking import GateAccessDecision

LedColor = Literal["green", "red", "amber"]
RelayAction = Literal["open", "deny", "pulse"]
RelayTransportFn = Callable[[str, bytes, float], int]


def _default_http_transport(url: str, body: bytes, timeout_seconds: float) -> int:
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            return int(resp.status)
    except urllib.error.HTTPError as exc:
        return int(exc.code)
    except urllib.error.URLError:
        return 0


class LedDisplayState(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    line_1: str = Field(min_length=1)
    line_2: str = Field(min_length=1)
    color: LedColor = "amber"
    barrier_open: bool = False
    updated_at_ms: int = Field(ge=0)


class GateBridgeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    relay_url: str | None = None
    dry_run: bool = True
    pulse_duration_ms: int = Field(default=1500, ge=100, le=30000)
    timeout_seconds: float = Field(default=3.0, gt=0.0, le=30.0)


class GateRelayDispatchRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    dispatch_id: str = Field(min_length=1)
    action: RelayAction
    plate_text: str = ""
    reason: str = Field(min_length=1)
    dry_run: bool
    delivered: bool
    status_code: int | None = None
    led: LedDisplayState
    timestamp_epoch_ms: int = Field(ge=0)


def _validate_relay_url(raw_url: str | None) -> str | None:
    if raw_url is None:
        return None
    clean = raw_url.strip()
    if not clean:
        return None
    parsed = urlsplit(clean)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise InvalidInputError(
            "relay_url must be a valid http:// or https:// URL",
            details={"relay_url": raw_url},
        )
    return clean


class GateHardwareBridge:
    """Thread-safe hardware barrier relay dispatcher and live LED display controller."""

    def __init__(
        self,
        config: GateBridgeConfig | None = None,
        *,
        transport: RelayTransportFn | None = None,
        max_history: int = 100,
    ) -> None:
        self._lock = threading.Lock()
        self._config = config if config is not None else GateBridgeConfig()
        self._transport: RelayTransportFn = (
            transport if transport is not None else _default_http_transport
        )
        self._history: deque[GateRelayDispatchRecord] = deque(maxlen=max(1, max_history))
        self._display = LedDisplayState(
            line_1="PLATE-VISION KAPISI",
            line_2="ARAC BEKLENIYOR",
            color="amber",
            barrier_open=False,
            updated_at_ms=int(time.time() * 1000),
        )
        self._seq = 1

    def get_config(self) -> GateBridgeConfig:
        with self._lock:
            return self._config

    def update_config(self, new_cfg: GateBridgeConfig) -> GateBridgeConfig:
        validated_url = _validate_relay_url(new_cfg.relay_url)
        normalized = GateBridgeConfig(
            relay_url=validated_url,
            dry_run=new_cfg.dry_run,
            pulse_duration_ms=new_cfg.pulse_duration_ms,
            timeout_seconds=new_cfg.timeout_seconds,
        )
        with self._lock:
            self._config = normalized
            return self._config

    def current_display(self) -> LedDisplayState:
        with self._lock:
            return self._display

    def history(self, *, limit: int = 20) -> tuple[GateRelayDispatchRecord, ...]:
        capped = max(1, limit)
        with self._lock:
            return tuple(reversed(list(self._history)[-capped:]))

    def _emit_relay(
        self,
        *,
        action: RelayAction,
        plate_text: str,
        reason: str,
        led: LedDisplayState,
    ) -> GateRelayDispatchRecord:
        with self._lock:
            cfg = self._config
            dispatch_id = f"gate_{self._seq:06d}"
            self._seq += 1
            self._display = led

        ts_ms = led.updated_at_ms
        delivered = True
        status_code: int | None = 200
        if not cfg.dry_run and cfg.relay_url is not None and action in ("open", "pulse"):
            body = json.dumps(
                {
                    "dispatch_id": dispatch_id,
                    "action": action,
                    "plate_text": plate_text,
                    "pulse_duration_ms": cfg.pulse_duration_ms,
                    "timestamp_epoch_ms": ts_ms,
                }
            ).encode("utf-8")
            status_code = self._transport(cfg.relay_url, body, cfg.timeout_seconds)
            delivered = 200 <= status_code < 300
        elif cfg.dry_run:
            status_code = None

        record = GateRelayDispatchRecord(
            dispatch_id=dispatch_id,
            action=action,
            plate_text=plate_text,
            reason=reason,
            dry_run=cfg.dry_run,
            delivered=delivered,
            status_code=status_code,
            led=led,
            timestamp_epoch_ms=ts_ms,
        )
        with self._lock:
            self._history.append(record)
        return record

    def dispatch_decision(
        self,
        decision: GateAccessDecision,
        *,
        direction: str,
        plate_text: str,
    ) -> GateRelayDispatchRecord:
        now_ms = int(time.time() * 1000)
        clean_plate = (
            decision.session.plate_text if decision.session else plate_text.strip().upper()
        )
        if decision.open_barrier:
            if direction == "exit":
                fee = decision.session.fee_amount if decision.session else 0.0
                curr = decision.session.currency if decision.session else "TRY"
                line_2 = f"GULE GULE ({fee:.2f} {curr})"
            else:
                line_2 = "HOS GELDINIZ - GECIS SERBEST"
            led = LedDisplayState(
                line_1=clean_plate or "ARAC",
                line_2=line_2,
                color="green",
                barrier_open=True,
                updated_at_ms=now_ms,
            )
            action: RelayAction = "open"
        else:
            led = LedDisplayState(
                line_1=clean_plate or "UYARI",
                line_2=f"GIRIS ENGELLENDI ({decision.reason.upper()})",
                color="red",
                barrier_open=False,
                updated_at_ms=now_ms,
            )
            action = "deny"

        return self._emit_relay(
            action=action,
            plate_text=clean_plate,
            reason=decision.reason,
            led=led,
        )

    def manual_pulse(
        self,
        *,
        line_1: str = "MANUEL ACILIS",
        line_2: str = "IYI YOLCULUKLAR",
    ) -> GateRelayDispatchRecord:
        now_ms = int(time.time() * 1000)
        led = LedDisplayState(
            line_1=line_1.strip() or "MANUEL ACILIS",
            line_2=line_2.strip() or "IYI YOLCULUKLAR",
            color="green",
            barrier_open=True,
            updated_at_ms=now_ms,
        )
        return self._emit_relay(
            action="pulse",
            plate_text="",
            reason="manual_pulse",
            led=led,
        )


__all__ = [
    "GateBridgeConfig",
    "GateHardwareBridge",
    "GateRelayDispatchRecord",
    "LedDisplayState",
]
