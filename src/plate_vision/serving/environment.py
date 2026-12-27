from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

VentilationMode = Literal["eco", "normal", "turbo", "emergency_purge"]
AirQualityLevel = Literal["good", "moderate", "warning", "hazardous"]


class FloorEnvironmentReading(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    reading_id: str
    floor: str
    co_ppm: float = Field(ge=0.0)
    temperature_c: float
    humidity_pct: float = Field(ge=0.0, le=100.0)
    quality_level: AirQualityLevel
    fan_mode_applied: VentilationMode
    recorded_epoch_ms: int = Field(ge=0)


class FloorEnvironmentStatus(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    floor: str
    fan_mode: VentilationMode
    lighting_pct: int = Field(ge=0, le=100)
    last_co_ppm: float = Field(ge=0.0)
    last_level: AirQualityLevel
    updated_epoch_ms: int = Field(ge=0)


class GarageEnvironmentSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    floors: tuple[FloorEnvironmentStatus, ...]
    warning_floors_count: int = Field(ge=0)
    readings: tuple[FloorEnvironmentReading, ...]


def _as_mode(raw: str) -> VentilationMode:
    val = raw.strip().lower()
    if val == "eco":
        return "eco"
    if val == "turbo":
        return "turbo"
    if val == "emergency_purge":
        return "emergency_purge"
    return "normal"


def _as_level(raw: str) -> AirQualityLevel:
    val = raw.strip().lower()
    if val == "moderate":
        return "moderate"
    if val == "warning":
        return "warning"
    if val == "hazardous":
        return "hazardous"
    return "good"


def _classify_co(co_ppm: float) -> tuple[AirQualityLevel, VentilationMode]:
    if co_ppm >= 100.0:
        return "hazardous", "emergency_purge"
    if co_ppm >= 50.0:
        return "warning", "turbo"
    if co_ppm >= 25.0:
        return "moderate", "normal"
    return "good", "eco"


class GarageEnvironmentMonitor:
    """Dual-dialect garage CO air quality and ventilation fan controller."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema_and_seed()

    def _ensure_schema_and_seed(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS floor_ventilation_state ("
                    "floor TEXT PRIMARY KEY, "
                    "fan_mode TEXT NOT NULL, "
                    "lighting_pct INTEGER NOT NULL, "
                    "last_co_ppm REAL NOT NULL, "
                    "last_level TEXT NOT NULL, "
                    "updated_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS floor_air_readings ("
                    "reading_id TEXT PRIMARY KEY, "
                    "floor TEXT NOT NULL, "
                    "co_ppm REAL NOT NULL, "
                    "temperature_c REAL NOT NULL, "
                    "humidity_pct REAL NOT NULL, "
                    "quality_level TEXT NOT NULL, "
                    "fan_mode_applied TEXT NOT NULL, "
                    "recorded_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            row = conn.execute("SELECT COUNT(*) FROM floor_ventilation_state;").fetchone()
            if int(row[0] if row is not None else 0) == 0:
                now_ms = int(time.time() * 1000)
                sql = self.engine.adapt_sql(
                    "INSERT INTO floor_ventilation_state "
                    "(floor, fan_mode, lighting_pct, last_co_ppm, last_level, updated_epoch_ms) "
                    "VALUES (?, 'normal', 100, 12.0, 'good', ?);"
                )
                for floor in ("K1", "K2", "B1"):
                    conn.execute(sql, (floor, now_ms))
            conn.commit()

    def record_reading(
        self,
        *,
        floor: str,
        co_ppm: float,
        temperature_c: float,
        humidity_pct: float,
    ) -> FloorEnvironmentReading:
        clean_floor = floor.strip().upper()
        if not clean_floor:
            raise InvalidInputError("floor must not be empty")
        if co_ppm < 0.0 or humidity_pct < 0.0 or humidity_pct > 100.0:
            raise InvalidInputError("co_ppm >= 0 and humidity_pct in [0, 100] required")
        level, fan_mode = _classify_co(co_ppm)
        now_ms = int(time.time() * 1000)
        reading_id = f"air-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            exists = conn.execute(
                self.engine.adapt_sql("SELECT floor FROM floor_ventilation_state WHERE floor = ?;"),
                (clean_floor,),
            ).fetchone()
            if exists is None:
                raise InvalidInputError(f"Unknown garage floor: {clean_floor}")
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO floor_air_readings "
                    "(reading_id, floor, co_ppm, temperature_c, humidity_pct, quality_level, "
                    "fan_mode_applied, recorded_epoch_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?);"
                ),
                (
                    reading_id,
                    clean_floor,
                    round(co_ppm, 2),
                    round(temperature_c, 2),
                    round(humidity_pct, 2),
                    level,
                    fan_mode,
                    now_ms,
                ),
            )
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE floor_ventilation_state "
                    "SET fan_mode = ?, last_co_ppm = ?, last_level = ?, updated_epoch_ms = ? "
                    "WHERE floor = ?;"
                ),
                (fan_mode, round(co_ppm, 2), level, now_ms, clean_floor),
            )
            conn.commit()
        return FloorEnvironmentReading(
            reading_id=reading_id,
            floor=clean_floor,
            co_ppm=round(co_ppm, 2),
            temperature_c=round(temperature_c, 2),
            humidity_pct=round(humidity_pct, 2),
            quality_level=level,
            fan_mode_applied=fan_mode,
            recorded_epoch_ms=now_ms,
        )

    def set_ventilation_mode(
        self,
        floor: str,
        *,
        mode: VentilationMode,
        lighting_pct: int = 100,
    ) -> FloorEnvironmentStatus:
        clean_floor = floor.strip().upper()
        safe_light = max(0, min(100, int(lighting_pct)))
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            exists = conn.execute(
                self.engine.adapt_sql("SELECT floor FROM floor_ventilation_state WHERE floor = ?;"),
                (clean_floor,),
            ).fetchone()
            if exists is None:
                raise InvalidInputError(f"Unknown garage floor: {clean_floor}")
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE floor_ventilation_state "
                    "SET fan_mode = ?, lighting_pct = ?, updated_epoch_ms = ? WHERE floor = ?;"
                ),
                (mode, safe_light, now_ms, clean_floor),
            )
            conn.commit()
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT floor, fan_mode, lighting_pct, last_co_ppm, last_level, "
                    "updated_epoch_ms FROM floor_ventilation_state WHERE floor = ?;"
                ),
                (clean_floor,),
            ).fetchone()
        assert row is not None
        return FloorEnvironmentStatus(
            floor=str(row[0]),
            fan_mode=_as_mode(str(row[1])),
            lighting_pct=max(0, min(100, int(str(row[2])))),
            last_co_ppm=float(str(row[3])),
            last_level=_as_level(str(row[4])),
            updated_epoch_ms=max(0, int(str(row[5]))),
        )

    def summary(self, *, limit: int = 40) -> GarageEnvironmentSummary:
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            frows = conn.execute(
                "SELECT floor, fan_mode, lighting_pct, last_co_ppm, last_level, "
                "updated_epoch_ms FROM floor_ventilation_state ORDER BY floor ASC;"
            ).fetchall()
            rrows = conn.execute(
                self.engine.adapt_sql(
                    "SELECT reading_id, floor, co_ppm, temperature_c, humidity_pct, "
                    "quality_level, fan_mode_applied, recorded_epoch_ms "
                    "FROM floor_air_readings ORDER BY recorded_epoch_ms DESC LIMIT ?;"
                ),
                (clamped,),
            ).fetchall()
        floors = tuple(
            FloorEnvironmentStatus(
                floor=str(r[0]),
                fan_mode=_as_mode(str(r[1])),
                lighting_pct=max(0, min(100, int(str(r[2])))),
                last_co_ppm=float(str(r[3])),
                last_level=_as_level(str(r[4])),
                updated_epoch_ms=max(0, int(str(r[5]))),
            )
            for r in frows
        )
        readings = tuple(
            FloorEnvironmentReading(
                reading_id=str(r[0]),
                floor=str(r[1]),
                co_ppm=float(str(r[2])),
                temperature_c=float(str(r[3])),
                humidity_pct=float(str(r[4])),
                quality_level=_as_level(str(r[5])),
                fan_mode_applied=_as_mode(str(r[6])),
                recorded_epoch_ms=max(0, int(str(r[7]))),
            )
            for r in rrows
        )
        warn_cnt = sum(1 for f in floors if f.last_level in ("warning", "hazardous"))
        return GarageEnvironmentSummary(
            floors=floors,
            warning_floors_count=warn_cnt,
            readings=readings,
        )


__all__ = [
    "AirQualityLevel",
    "FloorEnvironmentReading",
    "FloorEnvironmentStatus",
    "GarageEnvironmentMonitor",
    "GarageEnvironmentSummary",
    "VentilationMode",
]
