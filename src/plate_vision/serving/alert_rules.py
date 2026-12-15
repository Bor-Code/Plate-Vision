import sqlite3
import threading
import time
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import DataIOError, InvalidInputError
from plate_vision.video.parking import ParkingLotManager

AnomalyRuleType = Literal["overstay", "night_entry", "rapid_reentry"]


class AnomalyRule(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str = Field(min_length=1)
    rule_type: AnomalyRuleType
    enabled: bool = True
    threshold_minutes: float = Field(default=1440.0, gt=0.0)
    start_hour_utc: int = Field(default=0, ge=0, le=23)
    end_hour_utc: int = Field(default=6, ge=0, le=23)
    window_minutes: float = Field(default=60.0, gt=0.0)
    max_events_in_window: int = Field(default=3, ge=2)
    description: str = ""


class AnomalyAlert(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str = Field(min_length=1)
    rule_type: AnomalyRuleType
    plate_text: str = Field(min_length=2)
    country_code: str = Field(min_length=2)
    summary: str = Field(min_length=1)
    timestamp_epoch_ms: int = Field(ge=0)


def _hour_in_window(hour: int, start_hour: int, end_hour: int) -> bool:
    if start_hour == end_hour:
        return True
    if start_hour < end_hour:
        return start_hour <= hour < end_hour
    return hour >= start_hour or hour < end_hour


class AnomalyRuleEngine:
    """Thread-safe smart anomaly rule engine backed by optional SQLite."""

    def __init__(self, *, db_path: Path | None = None) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._rules: dict[str, AnomalyRule] = {}
        if self.db_path is not None:
            self._init_and_load_db(self.db_path)

    def _init_and_load_db(self, db_path: Path) -> None:
        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(db_path)) as conn:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS anomaly_rules ("
                    "rule_id TEXT PRIMARY KEY, "
                    "payload_json TEXT NOT NULL"
                    ");"
                )
                for row in conn.execute(
                    "SELECT rule_id, payload_json FROM anomaly_rules;"
                ).fetchall():
                    rule = AnomalyRule.model_validate_json(str(row[1]))
                    self._rules[str(row[0])] = rule
                conn.commit()
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise DataIOError(
                f"Failed to initialize anomaly rules SQLite store at {db_path}",
                details={"path": str(db_path), "reason": str(exc)},
            ) from exc

    def _persist_rule(self, rule: AnomalyRule) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO anomaly_rules (rule_id, payload_json) VALUES (?, ?);",
                    (rule.rule_id, rule.model_dump_json()),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to persist anomaly rule {rule.rule_id} to {self.db_path}",
                details={"rule_id": rule.rule_id, "reason": str(exc)},
            ) from exc

    def _delete_rule_db(self, rule_id: str) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute("DELETE FROM anomaly_rules WHERE rule_id = ?;", (rule_id,))
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to delete anomaly rule {rule_id} from {self.db_path}",
                details={"rule_id": rule_id, "reason": str(exc)},
            ) from exc

    def upsert_rule(self, rule: AnomalyRule) -> AnomalyRule:
        clean_id = rule.rule_id.strip()
        if not clean_id:
            raise InvalidInputError("rule_id must not be empty")
        normalized = AnomalyRule(
            rule_id=clean_id,
            rule_type=rule.rule_type,
            enabled=rule.enabled,
            threshold_minutes=rule.threshold_minutes,
            start_hour_utc=rule.start_hour_utc,
            end_hour_utc=rule.end_hour_utc,
            window_minutes=rule.window_minutes,
            max_events_in_window=rule.max_events_in_window,
            description=rule.description.strip(),
        )
        with self._lock:
            self._rules[clean_id] = normalized
            self._persist_rule(normalized)
        return normalized

    def list_rules(self) -> tuple[AnomalyRule, ...]:
        with self._lock:
            return tuple(self._rules[rid] for rid in sorted(self._rules))

    def remove_rule(self, rule_id: str) -> bool:
        clean_id = rule_id.strip()
        with self._lock:
            existed = self._rules.pop(clean_id, None) is not None
            if existed:
                self._delete_rule_db(clean_id)
            return existed

    def evaluate_parking(
        self,
        parking: ParkingLotManager,
        *,
        now_epoch_ms: int | None = None,
    ) -> tuple[AnomalyAlert, ...]:
        now_ms = now_epoch_ms if now_epoch_ms is not None else int(time.time() * 1000)
        rules = [r for r in self.list_rules() if r.enabled]
        if not rules:
            return ()

        active = parking.active_sessions()
        closed = parking.closed_sessions()
        all_sessions = (*active, *closed)
        alerts: list[AnomalyAlert] = []

        for rule in rules:
            if rule.rule_type == "overstay":
                for s in active:
                    elapsed_mins = (now_ms - s.entry_timestamp_ms) / 60_000.0
                    if elapsed_mins >= rule.threshold_minutes:
                        alerts.append(
                            AnomalyAlert(
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                plate_text=s.plate_text,
                                country_code=s.country_code,
                                summary=(
                                    f"Overstay ({elapsed_mins:.1f}m >= {rule.threshold_minutes}m): "
                                    f"{s.plate_text}"
                                ),
                                timestamp_epoch_ms=now_ms,
                            )
                        )
            elif rule.rule_type == "night_entry":
                for s in active:
                    entry_hour = datetime.fromtimestamp(s.entry_timestamp_ms / 1000.0, tz=UTC).hour
                    if _hour_in_window(entry_hour, rule.start_hour_utc, rule.end_hour_utc):
                        alerts.append(
                            AnomalyAlert(
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                plate_text=s.plate_text,
                                country_code=s.country_code,
                                summary=f"Night entry (UTC {entry_hour:02d}:xx): {s.plate_text}",
                                timestamp_epoch_ms=now_ms,
                            )
                        )
            elif rule.rule_type == "rapid_reentry":
                cutoff_ms = now_ms - int(rule.window_minutes * 60_000.0)
                counts: dict[tuple[str, str], int] = {}
                for s in all_sessions:
                    if cutoff_ms <= s.entry_timestamp_ms <= now_ms:
                        key = (s.country_code, s.plate_text)
                        counts[key] = counts.get(key, 0) + 1
                for (code, plate), cnt in sorted(counts.items()):
                    if cnt >= rule.max_events_in_window:
                        alerts.append(
                            AnomalyAlert(
                                rule_id=rule.rule_id,
                                rule_type=rule.rule_type,
                                plate_text=plate,
                                country_code=code,
                                summary=(
                                    f"Rapid reentry ({cnt}x in {rule.window_minutes}m): {plate}"
                                ),
                                timestamp_epoch_ms=now_ms,
                            )
                        )
        return tuple(alerts)


__all__ = [
    "AnomalyAlert",
    "AnomalyRule",
    "AnomalyRuleEngine",
    "AnomalyRuleType",
]
