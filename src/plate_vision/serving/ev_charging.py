from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

ChargerType = Literal["AC_22KW", "DC_60KW", "DC_120KW"]
ChargerStatus = Literal["available", "charging", "completed", "fault"]


class EvChargerBay(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    charger_id: str
    charger_type: ChargerType
    status: ChargerStatus
    rate_per_kwh: float = Field(gt=0.0)
    idle_fee_per_min: float = Field(ge=0.0)
    current_plate: str
    active_session_id: str
    updated_epoch_ms: int = Field(ge=0)


class EvChargingSession(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    session_id: str
    charger_id: str
    plate_text: str
    status: Literal["active", "completed"]
    kwh_delivered: float = Field(ge=0.0)
    idle_minutes: float = Field(ge=0.0)
    energy_cost: float = Field(ge=0.0)
    idle_cost: float = Field(ge=0.0)
    total_cost: float = Field(ge=0.0)
    started_epoch_ms: int = Field(ge=0)
    ended_epoch_ms: int | None = None


class EvStationSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_chargers: int = Field(ge=0)
    available_chargers: int = Field(ge=0)
    charging_chargers: int = Field(ge=0)
    fault_chargers: int = Field(ge=0)
    total_kwh_delivered: float = Field(ge=0.0)
    total_revenue: float = Field(ge=0.0)
    chargers: tuple[EvChargerBay, ...]
    sessions: tuple[EvChargingSession, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_charger_type(raw: str) -> ChargerType:
    val = raw.strip().upper()
    if val == "DC_60KW":
        return "DC_60KW"
    if val == "DC_120KW":
        return "DC_120KW"
    return "AC_22KW"


def _as_charger_status(raw: str) -> ChargerStatus:
    val = raw.strip().lower()
    if val == "charging":
        return "charging"
    if val == "completed":
        return "completed"
    if val == "fault":
        return "fault"
    return "available"


class EvChargingManager:
    """Dual-dialect EV charging station manager with kWh and idle fee billing."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema_and_seed()

    def _ensure_schema_and_seed(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS ev_chargers ("
                    "charger_id TEXT PRIMARY KEY, "
                    "charger_type TEXT NOT NULL, "
                    "status TEXT NOT NULL, "
                    "rate_per_kwh REAL NOT NULL, "
                    "idle_fee_per_min REAL NOT NULL, "
                    "current_plate TEXT NOT NULL, "
                    "active_session_id TEXT NOT NULL, "
                    "updated_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS ev_sessions ("
                    "session_id TEXT PRIMARY KEY, "
                    "charger_id TEXT NOT NULL, "
                    "plate_text TEXT NOT NULL, "
                    "status TEXT NOT NULL, "
                    "kwh_delivered REAL NOT NULL, "
                    "idle_minutes REAL NOT NULL, "
                    "energy_cost REAL NOT NULL, "
                    "idle_cost REAL NOT NULL, "
                    "total_cost REAL NOT NULL, "
                    "started_epoch_ms INTEGER NOT NULL, "
                    "ended_epoch_ms INTEGER"
                    ");"
                )
            )
            row = conn.execute("SELECT COUNT(*) FROM ev_chargers;").fetchone()
            if int(row[0] if row is not None else 0) == 0:
                now_ms = int(time.time() * 1000)
                seeds: tuple[tuple[str, ChargerType, float, float], ...] = (
                    ("EV-01", "AC_22KW", 8.5, 2.0),
                    ("EV-02", "AC_22KW", 8.5, 2.0),
                    ("EV-03", "DC_60KW", 11.0, 2.0),
                    ("EV-04", "DC_120KW", 13.5, 2.0),
                )
                sql = self.engine.adapt_sql(
                    "INSERT INTO ev_chargers "
                    "(charger_id, charger_type, status, rate_per_kwh, idle_fee_per_min, "
                    "current_plate, active_session_id, updated_epoch_ms) "
                    "VALUES (?, ?, 'available', ?, ?, '', '', ?);"
                )
                for cid, ctype, rate, idle_fee in seeds:
                    conn.execute(sql, (cid, ctype, rate, idle_fee, now_ms))
            conn.commit()

    @staticmethod
    def _row_to_charger(row: tuple[object, ...]) -> EvChargerBay:
        return EvChargerBay(
            charger_id=str(row[0]),
            charger_type=_as_charger_type(str(row[1])),
            status=_as_charger_status(str(row[2])),
            rate_per_kwh=float(str(row[3])),
            idle_fee_per_min=float(str(row[4])),
            current_plate=str(row[5]),
            active_session_id=str(row[6]),
            updated_epoch_ms=max(0, int(str(row[7]))),
        )

    @staticmethod
    def _row_to_session(row: tuple[object, ...]) -> EvChargingSession:
        status_val: Literal["active", "completed"] = (
            "completed" if str(row[3]) == "completed" else "active"
        )
        ended_raw = row[10]
        return EvChargingSession(
            session_id=str(row[0]),
            charger_id=str(row[1]),
            plate_text=str(row[2]),
            status=status_val,
            kwh_delivered=float(str(row[4])),
            idle_minutes=float(str(row[5])),
            energy_cost=float(str(row[6])),
            idle_cost=float(str(row[7])),
            total_cost=float(str(row[8])),
            started_epoch_ms=max(0, int(str(row[9]))),
            ended_epoch_ms=int(str(ended_raw)) if ended_raw is not None else None,
        )

    def start_session(self, charger_id: str, plate_text: str) -> EvChargingSession:
        clean_id = charger_id.strip().upper()
        clean_plate = _normalize_plate(plate_text)
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must have at least 2 characters")
        now_ms = int(time.time() * 1000)
        session_id = f"ev-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT charger_id, charger_type, status, rate_per_kwh, idle_fee_per_min, "
                    "current_plate, active_session_id, updated_epoch_ms "
                    "FROM ev_chargers WHERE charger_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
            if row is None:
                raise InvalidInputError(f"Unknown EV charger: {clean_id}")
            charger = self._row_to_charger(tuple(row))
            if charger.status != "available":
                raise InvalidInputError(
                    f"Charger {clean_id} is not available (status={charger.status})"
                )
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO ev_sessions "
                    "(session_id, charger_id, plate_text, status, kwh_delivered, idle_minutes, "
                    "energy_cost, idle_cost, total_cost, started_epoch_ms, ended_epoch_ms) "
                    "VALUES (?, ?, ?, 'active', 0.0, 0.0, 0.0, 0.0, 0.0, ?, NULL);"
                ),
                (session_id, clean_id, clean_plate, now_ms),
            )
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE ev_chargers SET status = 'charging', current_plate = ?, "
                    "active_session_id = ?, updated_epoch_ms = ? WHERE charger_id = ?;"
                ),
                (clean_plate, session_id, now_ms, clean_id),
            )
            conn.commit()
        return EvChargingSession(
            session_id=session_id,
            charger_id=clean_id,
            plate_text=clean_plate,
            status="active",
            kwh_delivered=0.0,
            idle_minutes=0.0,
            energy_cost=0.0,
            idle_cost=0.0,
            total_cost=0.0,
            started_epoch_ms=now_ms,
            ended_epoch_ms=None,
        )

    def stop_session(
        self,
        session_id: str,
        *,
        kwh_delivered: float,
        idle_minutes: float = 0.0,
    ) -> EvChargingSession:
        clean_sid = session_id.strip()
        if kwh_delivered < 0.0 or idle_minutes < 0.0:
            raise InvalidInputError("kwh_delivered and idle_minutes must be non-negative")
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            srow = conn.execute(
                self.engine.adapt_sql(
                    "SELECT session_id, charger_id, plate_text, status, kwh_delivered, "
                    "idle_minutes, energy_cost, idle_cost, total_cost, started_epoch_ms, "
                    "ended_epoch_ms FROM ev_sessions WHERE session_id = ?;"
                ),
                (clean_sid,),
            ).fetchone()
            if srow is None:
                raise InvalidInputError(f"Unknown EV session: {clean_sid}")
            sess = self._row_to_session(tuple(srow))
            if sess.status == "completed":
                raise InvalidInputError(f"EV session {clean_sid} is already completed")
            crow = conn.execute(
                self.engine.adapt_sql(
                    "SELECT rate_per_kwh, idle_fee_per_min FROM ev_chargers WHERE charger_id = ?;"
                ),
                (sess.charger_id,),
            ).fetchone()
            rate = float(str(crow[0])) if crow is not None else 8.5
            idle_rate = float(str(crow[1])) if crow is not None else 2.0
            energy_cost = round(kwh_delivered * rate, 2)
            idle_cost = round(idle_minutes * idle_rate, 2)
            total_cost = round(energy_cost + idle_cost, 2)
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE ev_sessions SET status = 'completed', kwh_delivered = ?, "
                    "idle_minutes = ?, energy_cost = ?, idle_cost = ?, total_cost = ?, "
                    "ended_epoch_ms = ? WHERE session_id = ?;"
                ),
                (
                    kwh_delivered,
                    idle_minutes,
                    energy_cost,
                    idle_cost,
                    total_cost,
                    now_ms,
                    clean_sid,
                ),
            )
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE ev_chargers SET status = 'available', current_plate = '', "
                    "active_session_id = '', updated_epoch_ms = ? WHERE charger_id = ?;"
                ),
                (now_ms, sess.charger_id),
            )
            conn.commit()
        return EvChargingSession(
            session_id=sess.session_id,
            charger_id=sess.charger_id,
            plate_text=sess.plate_text,
            status="completed",
            kwh_delivered=round(kwh_delivered, 3),
            idle_minutes=round(idle_minutes, 2),
            energy_cost=energy_cost,
            idle_cost=idle_cost,
            total_cost=total_cost,
            started_epoch_ms=sess.started_epoch_ms,
            ended_epoch_ms=now_ms,
        )

    def update_charger(
        self,
        charger_id: str,
        *,
        status: ChargerStatus | None = None,
        rate_per_kwh: float | None = None,
        idle_fee_per_min: float | None = None,
    ) -> EvChargerBay:
        clean_id = charger_id.strip().upper()
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT charger_id, charger_type, status, rate_per_kwh, idle_fee_per_min, "
                    "current_plate, active_session_id, updated_epoch_ms "
                    "FROM ev_chargers WHERE charger_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
            if row is None:
                raise InvalidInputError(f"Unknown EV charger: {clean_id}")
            current = self._row_to_charger(tuple(row))
            new_status = status if status is not None else current.status
            new_rate = rate_per_kwh if rate_per_kwh is not None else current.rate_per_kwh
            new_idle = (
                idle_fee_per_min if idle_fee_per_min is not None else current.idle_fee_per_min
            )
            if new_rate <= 0.0 or new_idle < 0.0:
                raise InvalidInputError("rate_per_kwh must be > 0 and idle_fee_per_min >= 0")
            new_plate = "" if new_status in ("available", "fault") else current.current_plate
            new_sid = "" if new_status in ("available", "fault") else current.active_session_id
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE ev_chargers SET status = ?, rate_per_kwh = ?, idle_fee_per_min = ?, "
                    "current_plate = ?, active_session_id = ?, updated_epoch_ms = ? "
                    "WHERE charger_id = ?;"
                ),
                (new_status, new_rate, new_idle, new_plate, new_sid, now_ms, clean_id),
            )
            conn.commit()
            updated_row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT charger_id, charger_type, status, rate_per_kwh, idle_fee_per_min, "
                    "current_plate, active_session_id, updated_epoch_ms "
                    "FROM ev_chargers WHERE charger_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
        assert updated_row is not None
        return self._row_to_charger(tuple(updated_row))

    def summary(self, *, limit: int = 30) -> EvStationSummary:
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            crows = conn.execute(
                "SELECT charger_id, charger_type, status, rate_per_kwh, idle_fee_per_min, "
                "current_plate, active_session_id, updated_epoch_ms "
                "FROM ev_chargers ORDER BY charger_id ASC;"
            ).fetchall()
            srows = conn.execute(
                self.engine.adapt_sql(
                    "SELECT session_id, charger_id, plate_text, status, kwh_delivered, "
                    "idle_minutes, energy_cost, idle_cost, total_cost, started_epoch_ms, "
                    "ended_epoch_ms FROM ev_sessions ORDER BY started_epoch_ms DESC LIMIT ?;"
                ),
                (clamped,),
            ).fetchall()
            agg = conn.execute(
                "SELECT COALESCE(SUM(kwh_delivered), 0.0), COALESCE(SUM(total_cost), 0.0) "
                "FROM ev_sessions WHERE status = 'completed';"
            ).fetchone()
        chargers = tuple(self._row_to_charger(tuple(r)) for r in crows)
        sessions = tuple(self._row_to_session(tuple(r)) for r in srows)
        total_kwh = round(float(agg[0]) if agg is not None else 0.0, 3)
        total_rev = round(float(agg[1]) if agg is not None else 0.0, 2)
        return EvStationSummary(
            total_chargers=len(chargers),
            available_chargers=sum(1 for c in chargers if c.status == "available"),
            charging_chargers=sum(1 for c in chargers if c.status == "charging"),
            fault_chargers=sum(1 for c in chargers if c.status == "fault"),
            total_kwh_delivered=total_kwh,
            total_revenue=total_rev,
            chargers=chargers,
            sessions=sessions,
        )


__all__ = [
    "ChargerStatus",
    "ChargerType",
    "EvChargerBay",
    "EvChargingManager",
    "EvChargingSession",
    "EvStationSummary",
]
