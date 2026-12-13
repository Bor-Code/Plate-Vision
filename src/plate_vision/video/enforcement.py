import sqlite3
import threading
from collections.abc import Sequence
from contextlib import closing
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.data.profiles import get_country_profile
from plate_vision.utils.exceptions import ConfigurationError, DataIOError, InvalidInputError


class ViolationType(StrEnum):
    RED_LIGHT = "red_light"
    BUS_LANE = "bus_lane"
    RESTRICTED_ZONE = "restricted_zone"
    WRONG_WAY = "wrong_way"
    SHOULDER_DRIVING = "shoulder_driving"


class SignalPhase(StrEnum):
    GREEN = "green"
    YELLOW = "yellow"
    RED = "red"


class EnforcementZoneRule(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    zone_id: str = Field(min_length=1)
    violation_type: ViolationType
    fine_amount: float = Field(ge=0.0)
    currency: str = Field(default="TRY", min_length=3, max_length=3)
    red_light_grace_ms: int = Field(default=500, ge=0)
    cooldown_seconds: float = Field(default=60.0, ge=0.0)
    min_confidence: float = Field(default=0.75, ge=0.0, le=1.0)


class ViolationObservation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    zone_id: str = Field(min_length=1)
    plate_text: str = Field(min_length=2)
    country_code: str = Field(default="TR", min_length=2)
    timestamp_ms: int = Field(ge=0)
    confidence: float = Field(ge=0.0, le=1.0)
    frame_indices: tuple[int, ...] = (0,)
    signal_phase: SignalPhase | None = None
    signal_elapsed_ms: int = Field(default=0, ge=0)
    speed_kmh: float | None = Field(default=None, ge=0.0)


class TrafficViolationTicket(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ticket_id: str = Field(min_length=1)
    zone_id: str = Field(min_length=1)
    violation_type: ViolationType
    plate_text: str = Field(min_length=2)
    country_code: str = Field(min_length=2)
    timestamp_ms: int = Field(ge=0)
    confidence: float = Field(ge=0.0, le=1.0)
    frame_indices: tuple[int, ...]
    fine_amount: float = Field(ge=0.0)
    currency: str = Field(min_length=3, max_length=3)
    speed_kmh: float | None = None


class EnforcementSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_observations: int = Field(ge=0)
    tickets_issued: int = Field(ge=0)
    exempt_skipped: int = Field(ge=0)
    grace_or_compliant_skipped: int = Field(ge=0)
    low_confidence_skipped: int = Field(ge=0)
    cooldown_skipped: int = Field(ge=0)
    total_fine_amount: float = Field(ge=0.0)
    by_violation_type: dict[str, int]
    currency: str = Field(min_length=3, max_length=3)


class TrafficEnforcementEngine:
    def __init__(
        self,
        rules: Sequence[EnforcementZoneRule] | None = None,
        *,
        currency: str = "TRY",
        db_path: Path | None = None,
    ) -> None:
        self.currency = currency.strip().upper()
        if len(self.currency) != 3:
            raise ConfigurationError(
                "currency must be a 3-letter code",
                details={"currency": currency},
            )
        self.db_path = db_path
        self._lock = threading.Lock()
        self._rules: dict[str, EnforcementZoneRule] = {}
        self._exempt_plates: set[tuple[str, str, str | None]] = set()
        self._last_ticket_ms: dict[tuple[str, str, str, ViolationType], int] = {}
        self._tickets: list[TrafficViolationTicket] = []
        self._total_observations = 0
        self._exempt_skipped = 0
        self._grace_or_compliant_skipped = 0
        self._low_confidence_skipped = 0
        self._cooldown_skipped = 0
        self._next_seq = 1
        loaded_zones: set[str] = set()
        if self.db_path is not None:
            self._init_and_load_db(self.db_path)
            loaded_zones = set(self._rules.keys())
        if rules is not None:
            seen_arg_zones: set[str] = set()
            for rule in rules:
                if rule.zone_id in loaded_zones and rule.zone_id not in seen_arg_zones:
                    seen_arg_zones.add(rule.zone_id)
                    continue
                seen_arg_zones.add(rule.zone_id)
                self.register_rule(rule)

    def _init_and_load_db(self, db_path: Path) -> None:
        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(db_path)) as conn:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS enforcement_rules ("
                    "zone_id TEXT PRIMARY KEY, "
                    "payload_json TEXT NOT NULL"
                    ");"
                )
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS enforcement_exemptions ("
                    "country_code TEXT NOT NULL, "
                    "plate_text TEXT NOT NULL, "
                    "zone_key TEXT NOT NULL, "
                    "PRIMARY KEY (country_code, plate_text, zone_key)"
                    ");"
                )
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS enforcement_tickets ("
                    "seq INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "payload_json TEXT NOT NULL"
                    ");"
                )
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS enforcement_cooldowns ("
                    "country_code TEXT NOT NULL, "
                    "plate_text TEXT NOT NULL, "
                    "zone_id TEXT NOT NULL, "
                    "violation_type TEXT NOT NULL, "
                    "last_ticket_ms INTEGER NOT NULL, "
                    "PRIMARY KEY (country_code, plate_text, zone_id, violation_type)"
                    ");"
                )
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS enforcement_state_meta ("
                    "key TEXT PRIMARY KEY, "
                    "value_int INTEGER NOT NULL"
                    ");"
                )
                for row in conn.execute(
                    "SELECT zone_id, payload_json FROM enforcement_rules;"
                ).fetchall():
                    rule = EnforcementZoneRule.model_validate_json(str(row[1]))
                    self._rules[str(row[0])] = rule
                for row in conn.execute(
                    "SELECT country_code, plate_text, zone_key FROM enforcement_exemptions;"
                ).fetchall():
                    z_raw = str(row[2])
                    self._exempt_plates.add((str(row[0]), str(row[1]), z_raw or None))
                for row in conn.execute(
                    "SELECT payload_json FROM enforcement_tickets ORDER BY seq ASC;"
                ).fetchall():
                    self._tickets.append(TrafficViolationTicket.model_validate_json(str(row[0])))
                for row in conn.execute(
                    "SELECT country_code, plate_text, zone_id, violation_type, last_ticket_ms "
                    "FROM enforcement_cooldowns;"
                ).fetchall():
                    cd_key = (
                        str(row[0]),
                        str(row[1]),
                        str(row[2]),
                        ViolationType(str(row[3])),
                    )
                    self._last_ticket_ms[cd_key] = int(str(row[4]))
                meta_map = {
                    str(row[0]): int(str(row[1]))
                    for row in conn.execute(
                        "SELECT key, value_int FROM enforcement_state_meta;"
                    ).fetchall()
                }
                self._total_observations = meta_map.get("total_observations", 0)
                self._exempt_skipped = meta_map.get("exempt_skipped", 0)
                self._grace_or_compliant_skipped = meta_map.get("grace_or_compliant_skipped", 0)
                self._low_confidence_skipped = meta_map.get("low_confidence_skipped", 0)
                self._cooldown_skipped = meta_map.get("cooldown_skipped", 0)
                self._next_seq = max(1, meta_map.get("next_seq", len(self._tickets) + 1))
                conn.commit()
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise DataIOError(
                f"Failed to initialize enforcement SQLite store at {db_path}",
                details={"path": str(db_path), "reason": str(exc)},
            ) from exc

    def _persist_counters(self, conn: sqlite3.Connection) -> None:
        meta_items = (
            ("total_observations", self._total_observations),
            ("exempt_skipped", self._exempt_skipped),
            ("grace_or_compliant_skipped", self._grace_or_compliant_skipped),
            ("low_confidence_skipped", self._low_confidence_skipped),
            ("cooldown_skipped", self._cooldown_skipped),
            ("next_seq", self._next_seq),
        )
        for key, val in meta_items:
            conn.execute(
                "INSERT OR REPLACE INTO enforcement_state_meta (key, value_int) VALUES (?, ?);",
                (key, val),
            )

    def register_rule(self, rule: EnforcementZoneRule) -> None:
        with self._lock:
            if rule.zone_id in self._rules:
                raise ConfigurationError(
                    f"Duplicate enforcement zone_id: {rule.zone_id}",
                    details={"zone_id": rule.zone_id},
                )
            self._rules[rule.zone_id] = rule
            if self.db_path is not None:
                try:
                    with closing(sqlite3.connect(self.db_path)) as conn:
                        conn.execute(
                            "INSERT OR REPLACE INTO enforcement_rules (zone_id, payload_json) "
                            "VALUES (?, ?);",
                            (rule.zone_id, rule.model_dump_json()),
                        )
                        conn.commit()
                except sqlite3.Error as exc:
                    raise DataIOError(
                        f"Failed to persist enforcement rule to {self.db_path}",
                        details={"path": str(self.db_path), "reason": str(exc)},
                    ) from exc

    @staticmethod
    def _normalize_plate(plate_text: str, country_code: str) -> tuple[str, str]:
        code = country_code.strip().upper()
        profile = get_country_profile(code)
        normalized = profile.normalize(plate_text)
        if len(normalized) < 2:
            raise InvalidInputError(
                "Normalized plate_text must contain at least 2 characters",
                details={"plate_text": plate_text, "country_code": code},
            )
        return code, normalized

    def add_exempt_plate(
        self,
        plate_text: str,
        *,
        country_code: str = "TR",
        zone_id: str | None = None,
    ) -> str:
        code, norm = self._normalize_plate(plate_text, country_code)
        with self._lock:
            self._exempt_plates.add((code, norm, zone_id))
            if self.db_path is not None:
                try:
                    with closing(sqlite3.connect(self.db_path)) as conn:
                        conn.execute(
                            "INSERT OR IGNORE INTO enforcement_exemptions "
                            "(country_code, plate_text, zone_key) VALUES (?, ?, ?);",
                            (code, norm, zone_id or ""),
                        )
                        conn.commit()
                except sqlite3.Error as exc:
                    raise DataIOError(
                        f"Failed to persist exemption to {self.db_path}",
                        details={"path": str(self.db_path), "reason": str(exc)},
                    ) from exc
            return norm

    def _persist_evaluation(
        self,
        *,
        ticket: TrafficViolationTicket | None = None,
        cooldown_key: tuple[str, str, str, ViolationType] | None = None,
    ) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                if ticket is not None and cooldown_key is not None:
                    conn.execute(
                        "INSERT OR REPLACE INTO enforcement_cooldowns "
                        "(country_code, plate_text, zone_id, violation_type, last_ticket_ms) "
                        "VALUES (?, ?, ?, ?, ?);",
                        (
                            cooldown_key[0],
                            cooldown_key[1],
                            cooldown_key[2],
                            cooldown_key[3].value,
                            ticket.timestamp_ms,
                        ),
                    )
                    conn.execute(
                        "INSERT INTO enforcement_tickets (payload_json) VALUES (?);",
                        (ticket.model_dump_json(),),
                    )
                self._persist_counters(conn)
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to persist enforcement evaluation to {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    def evaluate(self, observation: ViolationObservation) -> TrafficViolationTicket | None:
        with self._lock:
            rule = self._rules.get(observation.zone_id)
            if rule is None:
                raise ConfigurationError(
                    f"Unknown enforcement zone_id: {observation.zone_id}",
                    details={"zone_id": observation.zone_id},
                )
            code, norm = self._normalize_plate(observation.plate_text, observation.country_code)
            self._total_observations += 1

            if observation.confidence < rule.min_confidence:
                self._low_confidence_skipped += 1
                self._persist_evaluation()
                return None

            if (code, norm, None) in self._exempt_plates or (
                code,
                norm,
                observation.zone_id,
            ) in self._exempt_plates:
                self._exempt_skipped += 1
                self._persist_evaluation()
                return None

            if rule.violation_type == ViolationType.RED_LIGHT and (
                observation.signal_phase != SignalPhase.RED
                or observation.signal_elapsed_ms < rule.red_light_grace_ms
            ):
                self._grace_or_compliant_skipped += 1
                self._persist_evaluation()
                return None

            cooldown_key = (code, norm, observation.zone_id, rule.violation_type)
            prev_ms = self._last_ticket_ms.get(cooldown_key)
            cooldown_ms = int(rule.cooldown_seconds * 1000.0)
            if prev_ms is not None and 0 <= (observation.timestamp_ms - prev_ms) < cooldown_ms:
                self._cooldown_skipped += 1
                self._persist_evaluation()
                return None

            self._last_ticket_ms[cooldown_key] = observation.timestamp_ms
            ticket = TrafficViolationTicket(
                ticket_id=f"{observation.zone_id}_tkt_{self._next_seq:06d}",
                zone_id=observation.zone_id,
                violation_type=rule.violation_type,
                plate_text=norm,
                country_code=code,
                timestamp_ms=observation.timestamp_ms,
                confidence=observation.confidence,
                frame_indices=observation.frame_indices,
                fine_amount=round(rule.fine_amount, 2),
                currency=rule.currency,
                speed_kmh=observation.speed_kmh,
            )
            self._next_seq += 1
            self._tickets.append(ticket)
            self._persist_evaluation(ticket=ticket, cooldown_key=cooldown_key)
            return ticket

    def tickets(self) -> list[TrafficViolationTicket]:
        with self._lock:
            return list(self._tickets)

    def summary(self) -> EnforcementSummary:
        with self._lock:
            counts: dict[str, int] = {}
            total_fines = 0.0
            for ticket in self._tickets:
                vtype = ticket.violation_type.value
                counts[vtype] = counts.get(vtype, 0) + 1
                total_fines += ticket.fine_amount

            return EnforcementSummary(
                total_observations=self._total_observations,
                tickets_issued=len(self._tickets),
                exempt_skipped=self._exempt_skipped,
                grace_or_compliant_skipped=self._grace_or_compliant_skipped,
                low_confidence_skipped=self._low_confidence_skipped,
                cooldown_skipped=self._cooldown_skipped,
                total_fine_amount=round(total_fines, 2),
                by_violation_type=counts,
                currency=self.currency,
            )


__all__ = [
    "EnforcementSummary",
    "EnforcementZoneRule",
    "SignalPhase",
    "TrafficEnforcementEngine",
    "TrafficViolationTicket",
    "ViolationObservation",
    "ViolationType",
]
