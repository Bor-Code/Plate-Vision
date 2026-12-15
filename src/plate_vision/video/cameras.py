import sqlite3
import threading
from collections import deque
from contextlib import closing
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.pipeline.watchlist import WatchlistMatcher
from plate_vision.utils.exceptions import DataIOError, InvalidInputError
from plate_vision.video.parking import GateAccessDecision, ParkingLotManager

CameraGateDirection = Literal["entry", "exit", "monitor"]
BarrierAction = Literal["opened", "denied", "monitor_only"]

_ALLOWED_STREAM_PREFIXES: tuple[str, ...] = (
    "rtsp://",
    "http://",
    "https://",
    "webcam://",
)


class CameraStreamConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    camera_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    stream_url: str = Field(min_length=4)
    gate_direction: CameraGateDirection = "entry"
    auto_barrier: bool = True
    enabled: bool = True
    country_code: str = Field(default="TR", min_length=2)


class CameraDispatchResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    camera_id: str
    camera_name: str
    gate_direction: CameraGateDirection
    plate_text: str
    country_code: str
    watchlist_categories: tuple[str, ...]
    barrier_action: BarrierAction
    parking_decision: GateAccessDecision | None = None
    timestamp_ms: int = Field(ge=0)


def _validate_stream_url(raw_url: str) -> str:
    cleaned = raw_url.strip()
    if not cleaned or "\x00" in cleaned or "\n" in cleaned or "\r" in cleaned:
        raise InvalidInputError(
            "stream_url contains invalid whitespace or control characters",
            details={"stream_url": raw_url},
        )
    lowered = cleaned.lower()
    if not any(lowered.startswith(prefix) for prefix in _ALLOWED_STREAM_PREFIXES):
        raise InvalidInputError(
            "stream_url must start with rtsp://, http://, https://, or webcam://",
            details={"stream_url": cleaned},
        )
    return cleaned


class CameraRegistryManager:
    """Thread-safe RTSP/IP camera registry with auto-barrier gate dispatch."""

    def __init__(self, db_path: Path | None = None, *, max_history: int = 100) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._cameras: dict[str, CameraStreamConfig] = {}
        self._history: deque[CameraDispatchResult] = deque(maxlen=max(1, max_history))
        if self.db_path is not None:
            self._init_and_load_db(self.db_path)

    def _init_and_load_db(self, db_path: Path) -> None:
        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(db_path)) as conn:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS camera_streams ("
                    "camera_id TEXT PRIMARY KEY, "
                    "payload_json TEXT NOT NULL"
                    ");"
                )
                for row in conn.execute(
                    "SELECT camera_id, payload_json FROM camera_streams;"
                ).fetchall():
                    cfg = CameraStreamConfig.model_validate_json(str(row[1]))
                    self._cameras[str(row[0])] = cfg
                conn.commit()
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise DataIOError(
                f"Failed to initialize camera registry SQLite store at {db_path}",
                details={"path": str(db_path), "reason": str(exc)},
            ) from exc

    def _persist_camera(self, cfg: CameraStreamConfig) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO camera_streams (camera_id, payload_json) "
                    "VALUES (?, ?);",
                    (cfg.camera_id, cfg.model_dump_json()),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to persist camera stream {cfg.camera_id} to {self.db_path}",
                details={"camera_id": cfg.camera_id, "reason": str(exc)},
            ) from exc

    def _delete_camera_db(self, camera_id: str) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute("DELETE FROM camera_streams WHERE camera_id = ?;", (camera_id,))
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to delete camera stream {camera_id} from {self.db_path}",
                details={"camera_id": camera_id, "reason": str(exc)},
            ) from exc

    def register_camera(self, cfg: CameraStreamConfig) -> CameraStreamConfig:
        clean_id = cfg.camera_id.strip()
        clean_name = cfg.name.strip()
        if not clean_id or not clean_name:
            raise InvalidInputError(
                "camera_id and name must be non-empty",
                details={"camera_id": cfg.camera_id, "name": cfg.name},
            )
        normalized = CameraStreamConfig(
            camera_id=clean_id,
            name=clean_name,
            stream_url=_validate_stream_url(cfg.stream_url),
            gate_direction=cfg.gate_direction,
            auto_barrier=cfg.auto_barrier,
            enabled=cfg.enabled,
            country_code=cfg.country_code.strip().upper(),
        )
        with self._lock:
            self._cameras[clean_id] = normalized
            self._persist_camera(normalized)
        return normalized

    def list_cameras(self) -> tuple[CameraStreamConfig, ...]:
        with self._lock:
            ordered = sorted(self._cameras.values(), key=lambda c: c.camera_id)
            return tuple(ordered)

    def get_camera(self, camera_id: str) -> CameraStreamConfig:
        clean_id = camera_id.strip()
        with self._lock:
            cfg = self._cameras.get(clean_id)
            if cfg is None:
                raise InvalidInputError(
                    f"Unknown camera_id: {clean_id}",
                    details={"camera_id": clean_id},
                )
            return cfg

    def remove_camera(self, camera_id: str) -> bool:
        clean_id = camera_id.strip()
        with self._lock:
            existed = self._cameras.pop(clean_id, None) is not None
            if existed:
                self._delete_camera_db(clean_id)
            return existed

    def dispatch_plate_event(
        self,
        camera_id: str,
        plate_text: str,
        *,
        timestamp_ms: int,
        parking: ParkingLotManager,
        watchlist: WatchlistMatcher,
        country_code: str | None = None,
    ) -> CameraDispatchResult:
        if timestamp_ms < 0:
            raise InvalidInputError(
                "timestamp_ms must be >= 0",
                details={"timestamp_ms": timestamp_ms},
            )
        cfg = self.get_camera(camera_id)
        resolved_country = (
            country_code.strip().upper()
            if country_code is not None and country_code.strip()
            else cfg.country_code
        )
        matches = watchlist.check(plate_text, country_code=resolved_country)
        wl_categories = tuple(sorted({m.entry.category.value for m in matches}))

        if not cfg.enabled or cfg.gate_direction == "monitor" or not cfg.auto_barrier:
            res = CameraDispatchResult(
                camera_id=cfg.camera_id,
                camera_name=cfg.name,
                gate_direction=cfg.gate_direction,
                plate_text=plate_text.strip().upper(),
                country_code=resolved_country,
                watchlist_categories=wl_categories,
                barrier_action="monitor_only",
                parking_decision=None,
                timestamp_ms=timestamp_ms,
            )
            with self._lock:
                self._history.append(res)
            return res

        if cfg.gate_direction == "entry":
            decision = parking.record_entry(
                plate_text,
                country_code=resolved_country,
                timestamp_ms=timestamp_ms,
            )
        else:
            decision = parking.record_exit(
                plate_text,
                country_code=resolved_country,
                timestamp_ms=timestamp_ms,
            )

        action: BarrierAction = "opened" if decision.open_barrier else "denied"
        resolved_plate = (
            decision.session.plate_text
            if decision.session is not None
            else plate_text.strip().upper()
        )
        res = CameraDispatchResult(
            camera_id=cfg.camera_id,
            camera_name=cfg.name,
            gate_direction=cfg.gate_direction,
            plate_text=resolved_plate,
            country_code=resolved_country,
            watchlist_categories=wl_categories,
            barrier_action=action,
            parking_decision=decision,
            timestamp_ms=timestamp_ms,
        )
        with self._lock:
            self._history.append(res)
        return res

    def recent_dispatches(self, *, limit: int = 20) -> tuple[CameraDispatchResult, ...]:
        capped = max(1, limit)
        with self._lock:
            return tuple(reversed(list(self._history)[-capped:]))


__all__ = [
    "BarrierAction",
    "CameraDispatchResult",
    "CameraGateDirection",
    "CameraRegistryManager",
    "CameraStreamConfig",
]
