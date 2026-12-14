import csv
import io
import math
import sqlite3
import threading
from contextlib import closing
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.data.profiles import get_country_profile
from plate_vision.pipeline.watchlist import WatchlistCategory, WatchlistMatcher
from plate_vision.utils.exceptions import ConfigurationError, DataIOError, InvalidInputError


class GateDirection(StrEnum):
    ENTRY = "entry"
    EXIT = "exit"


class ParkingTariffConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    grace_period_minutes: float = Field(default=15.0, ge=0.0)
    hourly_rate: float = Field(default=50.0, ge=0.0)
    daily_max_rate: float = Field(default=400.0, ge=0.0)
    vip_free_parking: bool = Field(default=True)
    currency: str = Field(default="TRY", min_length=3, max_length=3)


class ParkingSession(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    session_id: str = Field(min_length=1)
    plate_text: str = Field(min_length=2)
    country_code: str = Field(min_length=2)
    entry_timestamp_ms: int = Field(ge=0)
    exit_timestamp_ms: int | None = None
    duration_minutes: float = Field(default=0.0, ge=0.0)
    fee_amount: float = Field(default=0.0, ge=0.0)
    currency: str = Field(default="TRY", min_length=3, max_length=3)
    is_vip: bool = False
    is_active: bool = True
    zone_id: str = Field(default="MAIN", min_length=1)


class ParkingZone(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    zone_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    capacity: int = Field(ge=1)
    occupied: int = Field(default=0, ge=0)


class VisitorPass(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2)
    country_code: str = Field(default="TR", min_length=2)
    guest_name: str = Field(default="", max_length=120)
    zone_id: str = Field(default="MAIN", min_length=1)
    valid_until_epoch_ms: int = Field(ge=0)
    free_minutes: float = Field(default=120.0, ge=0.0)


class GateAccessDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    open_barrier: bool
    reason: str
    session: ParkingSession | None = None


class ParkingSubscription(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2)
    country_code: str = Field(default="TR", min_length=2)
    holder_name: str = Field(default="", max_length=120)
    plan_name: str = Field(default="monthly", min_length=1)
    valid_until_epoch_ms: int = Field(ge=0)
    free_parking: bool = True


class ParkingAnalyticsReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_entries: int = Field(ge=0)
    total_exits: int = Field(ge=0)
    active_count: int = Field(ge=0)
    vip_sessions: int = Field(ge=0)
    total_revenue: float = Field(ge=0.0)
    average_duration_minutes: float = Field(ge=0.0)
    average_fee: float = Field(ge=0.0)
    currency: str = Field(min_length=3, max_length=3)
    hourly_entries: dict[str, int]
    daily_revenue: dict[str, float]


class ParkingLotManager:
    def __init__(
        self,
        tariff: ParkingTariffConfig | None = None,
        watchlist: WatchlistMatcher | None = None,
        *,
        capacity: int = 500,
        db_path: Path | None = None,
    ) -> None:
        if capacity < 1:
            raise ConfigurationError(
                "capacity must be >= 1",
                details={"capacity": capacity},
            )
        self.tariff = tariff if tariff is not None else ParkingTariffConfig()
        self.watchlist = watchlist
        self.capacity = capacity
        self.db_path = db_path
        self._lock = threading.Lock()
        self._active_sessions: dict[str, ParkingSession] = {}
        self._closed_sessions: list[ParkingSession] = []
        self._subscriptions: dict[str, ParkingSubscription] = {}
        self._zones: dict[str, ParkingZone] = {}
        self._visitor_passes: dict[str, VisitorPass] = {}
        self._next_seq = 1
        if self.db_path is not None:
            self._init_and_load_db(self.db_path)

    def _init_and_load_db(self, db_path: Path) -> None:
        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(db_path)) as conn:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS parking_active_sessions ("
                    "plate_key TEXT PRIMARY KEY, "
                    "payload_json TEXT NOT NULL"
                    ");"
                )
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS parking_closed_sessions ("
                    "seq INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "payload_json TEXT NOT NULL"
                    ");"
                )
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS parking_state_meta ("
                    "key TEXT PRIMARY KEY, "
                    "value_int INTEGER NOT NULL"
                    ");"
                )
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS parking_tariff_config ("
                    "key TEXT PRIMARY KEY, "
                    "payload_json TEXT NOT NULL"
                    ");"
                )
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS parking_subscriptions ("
                    "plate_key TEXT PRIMARY KEY, "
                    "payload_json TEXT NOT NULL"
                    ");"
                )
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS parking_zones ("
                    "zone_id TEXT PRIMARY KEY, "
                    "payload_json TEXT NOT NULL"
                    ");"
                )
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS parking_visitor_passes ("
                    "plate_key TEXT PRIMARY KEY, "
                    "payload_json TEXT NOT NULL"
                    ");"
                )
                for row in conn.execute(
                    "SELECT zone_id, payload_json FROM parking_zones;"
                ).fetchall():
                    zone = ParkingZone.model_validate_json(str(row[1]))
                    self._zones[str(row[0])] = zone
                for row in conn.execute(
                    "SELECT plate_key, payload_json FROM parking_visitor_passes;"
                ).fetchall():
                    vpass = VisitorPass.model_validate_json(str(row[1]))
                    self._visitor_passes[str(row[0])] = vpass
                for row in conn.execute(
                    "SELECT plate_key, payload_json FROM parking_subscriptions;"
                ).fetchall():
                    sub = ParkingSubscription.model_validate_json(str(row[1]))
                    self._subscriptions[str(row[0])] = sub
                tariff_row = conn.execute(
                    "SELECT payload_json FROM parking_tariff_config WHERE key = 'active';"
                ).fetchone()
                if tariff_row is not None:
                    self.tariff = ParkingTariffConfig.model_validate_json(str(tariff_row[0]))
                for row in conn.execute(
                    "SELECT plate_key, payload_json FROM parking_active_sessions;"
                ).fetchall():
                    session = ParkingSession.model_validate_json(str(row[1]))
                    self._active_sessions[str(row[0])] = session
                for row in conn.execute(
                    "SELECT payload_json FROM parking_closed_sessions ORDER BY seq ASC;"
                ).fetchall():
                    self._closed_sessions.append(ParkingSession.model_validate_json(str(row[0])))
                seq_row = conn.execute(
                    "SELECT value_int FROM parking_state_meta WHERE key = 'next_seq';"
                ).fetchone()
                if seq_row is not None:
                    self._next_seq = max(1, int(str(seq_row[0])))
                else:
                    total = len(self._active_sessions) + len(self._closed_sessions)
                    if total > 0:
                        self._next_seq = total + 1
                conn.commit()
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise DataIOError(
                f"Failed to initialize parking SQLite store at {db_path}",
                details={"path": str(db_path), "reason": str(exc)},
            ) from exc

    def _persist_entry(self, key: str, session: ParkingSession) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO parking_active_sessions (plate_key, payload_json) "
                    "VALUES (?, ?);",
                    (key, session.model_dump_json()),
                )
                conn.execute(
                    "INSERT OR REPLACE INTO parking_state_meta (key, value_int) "
                    "VALUES ('next_seq', ?);",
                    (self._next_seq,),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to persist parking entry to {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    def _persist_exit(self, key: str, closed: ParkingSession) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "DELETE FROM parking_active_sessions WHERE plate_key = ?;",
                    (key,),
                )
                conn.execute(
                    "INSERT INTO parking_closed_sessions (payload_json) VALUES (?);",
                    (closed.model_dump_json(),),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to persist parking exit to {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    @staticmethod
    def _normalize_plate(plate_text: str, country_code: str) -> tuple[str, str]:
        code = country_code.strip().upper()
        profile = get_country_profile(code)
        norm = profile.normalize(plate_text)
        if len(norm) < 2:
            raise InvalidInputError(
                "Normalized plate_text must contain at least 2 characters",
                details={"plate_text": plate_text, "country_code": code},
            )
        return code, norm

    def record_entry(
        self,
        plate_text: str,
        *,
        country_code: str = "TR",
        timestamp_ms: int,
        zone_id: str | None = None,
    ) -> GateAccessDecision:
        if timestamp_ms < 0:
            raise InvalidInputError(
                "timestamp_ms must be >= 0",
                details={"timestamp_ms": timestamp_ms},
            )
        code, norm = self._normalize_plate(plate_text, country_code)
        is_vip = False

        if self.watchlist is not None:
            matches = self.watchlist.check(norm, country_code=code)
            categories = {m.entry.category for m in matches}
            if WatchlistCategory.BLOCKLIST in categories or WatchlistCategory.STOLEN in categories:
                return GateAccessDecision(
                    open_barrier=False,
                    reason="watchlist_blocked",
                    session=None,
                )
            if WatchlistCategory.VIP in categories:
                is_vip = True

        key = f"{code}:{norm}"
        with self._lock:
            existing_sub = self._subscriptions.get(key)
            if (
                existing_sub is not None
                and existing_sub.free_parking
                and existing_sub.valid_until_epoch_ms >= timestamp_ms
            ):
                is_vip = True

            existing = self._active_sessions.get(key)
            if existing is not None:
                return GateAccessDecision(
                    open_barrier=False,
                    reason="already_parked",
                    session=existing,
                )

            if len(self._active_sessions) >= self.capacity:
                return GateAccessDecision(
                    open_barrier=False,
                    reason="lot_full",
                    session=None,
                )

            vpass = self._active_visitor_pass_locked(key, at_epoch_ms=timestamp_ms)
            raw_zone = zone_id.strip().upper() if zone_id is not None else ""
            resolved_zone = raw_zone or (vpass.zone_id if vpass is not None else "MAIN")
            zone_cfg = self._zones.get(resolved_zone)
            if zone_cfg is not None:
                zone_occ = sum(
                    1 for s in self._active_sessions.values() if s.zone_id == resolved_zone
                )
                if zone_occ >= zone_cfg.capacity:
                    return GateAccessDecision(
                        open_barrier=False,
                        reason="zone_full",
                        session=None,
                    )

            session = ParkingSession(
                session_id=f"sess_{self._next_seq:06d}",
                plate_text=norm,
                country_code=code,
                entry_timestamp_ms=timestamp_ms,
                currency=self.tariff.currency,
                is_vip=is_vip,
                is_active=True,
                zone_id=resolved_zone,
            )
            self._next_seq += 1
            self._active_sessions[key] = session
            self._persist_entry(key, session)
            return GateAccessDecision(
                open_barrier=True,
                reason="entry_granted",
                session=session,
            )

    def _compute_fee(
        self,
        duration_minutes: float,
        is_vip: bool,
        *,
        visitor_free_minutes: float | None = None,
    ) -> float:
        if is_vip and self.tariff.vip_free_parking:
            return 0.0
        if visitor_free_minutes is not None:
            effective_grace = max(self.tariff.grace_period_minutes, visitor_free_minutes)
            if duration_minutes <= effective_grace:
                return 0.0
            billable_minutes = duration_minutes - effective_grace
            billable_hours = math.ceil(billable_minutes / 60.0)
        else:
            if duration_minutes <= self.tariff.grace_period_minutes:
                return 0.0
            billable_hours = math.ceil(duration_minutes / 60.0)
        raw_fee = billable_hours * self.tariff.hourly_rate
        days = max(1, math.ceil(duration_minutes / 1440.0))
        capped = min(raw_fee, days * self.tariff.daily_max_rate)
        return round(capped, 2)

    def _active_visitor_pass_locked(
        self,
        key: str,
        *,
        at_epoch_ms: int,
    ) -> VisitorPass | None:
        vpass = self._visitor_passes.get(key)
        if vpass is not None and vpass.valid_until_epoch_ms >= at_epoch_ms:
            return vpass
        return None

    def record_exit(
        self,
        plate_text: str,
        *,
        country_code: str = "TR",
        timestamp_ms: int,
    ) -> GateAccessDecision:
        if timestamp_ms < 0:
            raise InvalidInputError(
                "timestamp_ms must be >= 0",
                details={"timestamp_ms": timestamp_ms},
            )
        code, norm = self._normalize_plate(plate_text, country_code)
        key = f"{code}:{norm}"
        with self._lock:
            active = self._active_sessions.get(key)
            if active is None:
                return GateAccessDecision(
                    open_barrier=False,
                    reason="no_active_session",
                    session=None,
                )
            if timestamp_ms < active.entry_timestamp_ms:
                raise InvalidInputError(
                    "Exit timestamp cannot precede entry timestamp",
                    details={
                        "entry_timestamp_ms": active.entry_timestamp_ms,
                        "exit_timestamp_ms": timestamp_ms,
                    },
                )

            duration_minutes = (timestamp_ms - active.entry_timestamp_ms) / 60_000.0
            vpass = self._active_visitor_pass_locked(key, at_epoch_ms=timestamp_ms)
            fee = self._compute_fee(
                duration_minutes,
                active.is_vip,
                visitor_free_minutes=vpass.free_minutes if vpass is not None else None,
            )
            closed = ParkingSession(
                session_id=active.session_id,
                plate_text=active.plate_text,
                country_code=active.country_code,
                entry_timestamp_ms=active.entry_timestamp_ms,
                exit_timestamp_ms=timestamp_ms,
                duration_minutes=round(duration_minutes, 4),
                fee_amount=fee,
                currency=active.currency,
                is_vip=active.is_vip,
                is_active=False,
                zone_id=active.zone_id,
            )
            del self._active_sessions[key]
            self._closed_sessions.append(closed)
            self._persist_exit(key, closed)
            return GateAccessDecision(
                open_barrier=True,
                reason="exit_granted",
                session=closed,
            )

    @property
    def occupancy_count(self) -> int:
        with self._lock:
            return len(self._active_sessions)

    def total_revenue(self) -> float:
        with self._lock:
            return round(sum(s.fee_amount for s in self._closed_sessions), 2)

    def active_sessions(self) -> tuple[ParkingSession, ...]:
        with self._lock:
            return tuple(self._active_sessions.values())

    def closed_sessions(self) -> tuple[ParkingSession, ...]:
        with self._lock:
            return tuple(self._closed_sessions)

    def _persist_tariff(self, cfg: ParkingTariffConfig) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO parking_tariff_config (key, payload_json) "
                    "VALUES ('active', ?);",
                    (cfg.model_dump_json(),),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to persist parking tariff to {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    def update_tariff(self, new_tariff: ParkingTariffConfig) -> ParkingTariffConfig:
        normalized = ParkingTariffConfig(
            grace_period_minutes=new_tariff.grace_period_minutes,
            hourly_rate=new_tariff.hourly_rate,
            daily_max_rate=new_tariff.daily_max_rate,
            vip_free_parking=new_tariff.vip_free_parking,
            currency=new_tariff.currency.strip().upper(),
        )
        with self._lock:
            self.tariff = normalized
            self._persist_tariff(normalized)
            return self.tariff

    @staticmethod
    def _in_range(
        ts_ms: int,
        since_epoch_ms: int | None,
        until_epoch_ms: int | None,
    ) -> bool:
        if since_epoch_ms is not None and ts_ms < since_epoch_ms:
            return False
        return not (until_epoch_ms is not None and ts_ms > until_epoch_ms)

    def _validate_window(
        self,
        since_epoch_ms: int | None,
        until_epoch_ms: int | None,
    ) -> None:
        if since_epoch_ms is not None and since_epoch_ms < 0:
            raise InvalidInputError(
                "since_epoch_ms must be >= 0",
                details={"since_epoch_ms": since_epoch_ms},
            )
        if until_epoch_ms is not None and until_epoch_ms < 0:
            raise InvalidInputError(
                "until_epoch_ms must be >= 0",
                details={"until_epoch_ms": until_epoch_ms},
            )
        if (
            since_epoch_ms is not None
            and until_epoch_ms is not None
            and until_epoch_ms < since_epoch_ms
        ):
            raise InvalidInputError(
                "until_epoch_ms must be >= since_epoch_ms",
                details={"since_epoch_ms": since_epoch_ms, "until_epoch_ms": until_epoch_ms},
            )

    def analytics_report(
        self,
        *,
        since_epoch_ms: int | None = None,
        until_epoch_ms: int | None = None,
    ) -> ParkingAnalyticsReport:
        self._validate_window(since_epoch_ms, until_epoch_ms)
        with self._lock:
            active_in_window = [
                s
                for s in self._active_sessions.values()
                if self._in_range(s.entry_timestamp_ms, since_epoch_ms, until_epoch_ms)
            ]
            closed_in_window = [
                s
                for s in self._closed_sessions
                if self._in_range(
                    s.exit_timestamp_ms
                    if s.exit_timestamp_ms is not None
                    else s.entry_timestamp_ms,
                    since_epoch_ms,
                    until_epoch_ms,
                )
            ]
            all_entries = [
                s
                for s in (*self._active_sessions.values(), *self._closed_sessions)
                if self._in_range(s.entry_timestamp_ms, since_epoch_ms, until_epoch_ms)
            ]
            hourly_entries: dict[str, int] = {}
            for s in all_entries:
                dt = datetime.fromtimestamp(s.entry_timestamp_ms / 1000.0, tz=UTC)
                bucket = f"{dt.hour:02d}:00"
                hourly_entries[bucket] = hourly_entries.get(bucket, 0) + 1

            daily_revenue: dict[str, float] = {}
            for s in closed_in_window:
                ts_ms = (
                    s.exit_timestamp_ms if s.exit_timestamp_ms is not None else s.entry_timestamp_ms
                )
                day_key = datetime.fromtimestamp(ts_ms / 1000.0, tz=UTC).strftime("%Y-%m-%d")
                daily_revenue[day_key] = round(daily_revenue.get(day_key, 0.0) + s.fee_amount, 2)

            total_exits = len(closed_in_window)
            total_rev = round(sum(s.fee_amount for s in closed_in_window), 2)
            avg_dur = (
                round(sum(s.duration_minutes for s in closed_in_window) / float(total_exits), 2)
                if total_exits > 0
                else 0.0
            )
            avg_fee = round(total_rev / float(total_exits), 2) if total_exits > 0 else 0.0
            vip_count = sum(1 for s in all_entries if s.is_vip)

            return ParkingAnalyticsReport(
                total_entries=len(all_entries),
                total_exits=total_exits,
                active_count=len(active_in_window),
                vip_sessions=vip_count,
                total_revenue=total_rev,
                average_duration_minutes=avg_dur,
                average_fee=avg_fee,
                currency=self.tariff.currency,
                hourly_entries=dict(sorted(hourly_entries.items())),
                daily_revenue=dict(sorted(daily_revenue.items())),
            )

    def export_sessions_csv(
        self,
        *,
        since_epoch_ms: int | None = None,
        until_epoch_ms: int | None = None,
    ) -> str:
        self._validate_window(since_epoch_ms, until_epoch_ms)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "session_id",
                "plate_text",
                "country_code",
                "is_active",
                "is_vip",
                "entry_timestamp_ms",
                "exit_timestamp_ms",
                "duration_minutes",
                "fee_amount",
                "currency",
            ]
        )
        with self._lock:
            sessions = sorted(
                (*self._active_sessions.values(), *self._closed_sessions),
                key=lambda item: (item.entry_timestamp_ms, item.session_id),
            )
            for s in sessions:
                if not self._in_range(s.entry_timestamp_ms, since_epoch_ms, until_epoch_ms):
                    continue
                writer.writerow(
                    [
                        s.session_id,
                        s.plate_text,
                        s.country_code,
                        s.is_active,
                        s.is_vip,
                        s.entry_timestamp_ms,
                        "" if s.exit_timestamp_ms is None else s.exit_timestamp_ms,
                        s.duration_minutes,
                        s.fee_amount,
                        s.currency,
                    ]
                )
        return buf.getvalue()

    def _persist_subscription(self, key: str, sub: ParkingSubscription) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO parking_subscriptions (plate_key, payload_json) "
                    "VALUES (?, ?);",
                    (key, sub.model_dump_json()),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to persist parking subscription to {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    def _delete_subscription_db(self, key: str) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "DELETE FROM parking_subscriptions WHERE plate_key = ?;",
                    (key,),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to delete parking subscription from {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    def register_subscription(
        self,
        *,
        plate_text: str,
        country_code: str = "TR",
        holder_name: str = "",
        plan_name: str = "monthly",
        valid_until_epoch_ms: int,
        free_parking: bool = True,
    ) -> ParkingSubscription:
        if valid_until_epoch_ms < 0:
            raise InvalidInputError(
                "valid_until_epoch_ms must be >= 0",
                details={"valid_until_epoch_ms": valid_until_epoch_ms},
            )
        code, norm = self._normalize_plate(plate_text, country_code)
        sub = ParkingSubscription(
            plate_text=norm,
            country_code=code,
            holder_name=holder_name.strip(),
            plan_name=plan_name.strip() or "monthly",
            valid_until_epoch_ms=valid_until_epoch_ms,
            free_parking=free_parking,
        )
        key = f"{code}:{norm}"
        with self._lock:
            self._subscriptions[key] = sub
            self._persist_subscription(key, sub)
        return sub

    def list_subscriptions(self) -> tuple[ParkingSubscription, ...]:
        with self._lock:
            return tuple(
                sorted(
                    self._subscriptions.values(),
                    key=lambda item: (item.country_code, item.plate_text),
                )
            )

    def remove_subscription(self, plate_text: str, *, country_code: str = "TR") -> bool:
        code, norm = self._normalize_plate(plate_text, country_code)
        key = f"{code}:{norm}"
        with self._lock:
            existed = self._subscriptions.pop(key, None) is not None
            if existed:
                self._delete_subscription_db(key)
            return existed

    def has_active_subscription(
        self,
        plate_text: str,
        *,
        country_code: str = "TR",
        timestamp_ms: int,
    ) -> bool:
        code, norm = self._normalize_plate(plate_text, country_code)
        key = f"{code}:{norm}"
        with self._lock:
            sub = self._subscriptions.get(key)
            return sub is not None and sub.valid_until_epoch_ms >= timestamp_ms

    def _persist_zone(self, zone: ParkingZone) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO parking_zones (zone_id, payload_json) VALUES (?, ?);",
                    (zone.zone_id, zone.model_dump_json()),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to persist parking zone to {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    def _persist_visitor_pass(self, key: str, vpass: VisitorPass) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO parking_visitor_passes (plate_key, payload_json) "
                    "VALUES (?, ?);",
                    (key, vpass.model_dump_json()),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to persist visitor pass to {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    def _delete_visitor_pass_db(self, key: str) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "DELETE FROM parking_visitor_passes WHERE plate_key = ?;",
                    (key,),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to delete visitor pass from {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    def upsert_zone(self, zone_id: str, *, name: str, capacity: int) -> ParkingZone:
        clean_id = zone_id.strip().upper()
        clean_name = name.strip() or clean_id
        if not clean_id:
            raise InvalidInputError("zone_id must not be empty")
        if capacity < 1:
            raise InvalidInputError("capacity must be >= 1", details={"capacity": capacity})
        with self._lock:
            occupied = sum(1 for s in self._active_sessions.values() if s.zone_id == clean_id)
            zone = ParkingZone(
                zone_id=clean_id,
                name=clean_name,
                capacity=capacity,
                occupied=occupied,
            )
            self._zones[clean_id] = zone
            self._persist_zone(zone)
            return zone

    def list_zones(self) -> tuple[ParkingZone, ...]:
        with self._lock:
            counts: dict[str, int] = {}
            for s in self._active_sessions.values():
                counts[s.zone_id] = counts.get(s.zone_id, 0) + 1
            result: list[ParkingZone] = []
            for zone_id in sorted(self._zones):
                z = self._zones[zone_id]
                result.append(
                    ParkingZone(
                        zone_id=z.zone_id,
                        name=z.name,
                        capacity=z.capacity,
                        occupied=counts.get(z.zone_id, 0),
                    )
                )
            return tuple(result)

    def register_visitor_pass(
        self,
        *,
        plate_text: str,
        country_code: str = "TR",
        guest_name: str = "",
        zone_id: str = "MAIN",
        valid_until_epoch_ms: int,
        free_minutes: float = 120.0,
    ) -> VisitorPass:
        if valid_until_epoch_ms < 0:
            raise InvalidInputError(
                "valid_until_epoch_ms must be >= 0",
                details={"valid_until_epoch_ms": valid_until_epoch_ms},
            )
        code, norm = self._normalize_plate(plate_text, country_code)
        clean_zone = zone_id.strip().upper() or "MAIN"
        vpass = VisitorPass(
            plate_text=norm,
            country_code=code,
            guest_name=guest_name.strip(),
            zone_id=clean_zone,
            valid_until_epoch_ms=valid_until_epoch_ms,
            free_minutes=max(0.0, free_minutes),
        )
        key = f"{code}:{norm}"
        with self._lock:
            self._visitor_passes[key] = vpass
            self._persist_visitor_pass(key, vpass)
        return vpass

    def list_visitor_passes(self) -> tuple[VisitorPass, ...]:
        with self._lock:
            return tuple(
                sorted(
                    self._visitor_passes.values(),
                    key=lambda item: (item.country_code, item.plate_text),
                )
            )

    def remove_visitor_pass(self, plate_text: str, *, country_code: str = "TR") -> bool:
        code, norm = self._normalize_plate(plate_text, country_code)
        key = f"{code}:{norm}"
        with self._lock:
            existed = self._visitor_passes.pop(key, None) is not None
            if existed:
                self._delete_visitor_pass_db(key)
            return existed

    def active_visitor_pass(
        self,
        plate_text: str,
        *,
        country_code: str = "TR",
        at_epoch_ms: int,
    ) -> VisitorPass | None:
        code, norm = self._normalize_plate(plate_text, country_code)
        key = f"{code}:{norm}"
        with self._lock:
            return self._active_visitor_pass_locked(key, at_epoch_ms=at_epoch_ms)


__all__ = [
    "GateAccessDecision",
    "GateDirection",
    "ParkingAnalyticsReport",
    "ParkingLotManager",
    "ParkingSession",
    "ParkingSubscription",
    "ParkingTariffConfig",
    "ParkingZone",
    "VisitorPass",
]
