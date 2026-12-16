import datetime as dt
import sqlite3
import threading
import time
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.plugins.operator_tools import OperatorNoteStore
from plate_vision.plugins.registry import PluginEventType

GateRuleConditionType = Literal["country_not_in", "plate_prefix", "after_hour_utc", "event_type"]
GateRuleActionType = Literal["create_urgent_note", "log_alert", "hold_review"]


class CustomGateRule(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str
    name: str
    condition_type: GateRuleConditionType
    condition_value: str
    action_type: GateRuleActionType
    enabled: bool = True
    created_epoch_ms: int = Field(ge=0)


class CustomGateRuleMatch(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str
    rule_name: str
    action_type: GateRuleActionType
    summary: str


class CustomGateRulesPlugin:
    """IFTTT-style dynamic rule engine plugin evaluated on gate and detection events."""

    plugin_id = "custom_gate_rules"
    name = "Dynamic Gate Rules (IFTTT)"
    version = "1.0.0"
    description = (
        "Evaluates admin-defined conditions (foreign country, plate prefix, night hours) "
        "and creates urgent operator alerts."
    )
    default_enabled = True

    def __init__(self, db_path: str | Path | None = None) -> None:
        self._lock = threading.RLock()
        self._db_path: Path | None = Path(db_path) if db_path is not None else None
        self._rules: dict[str, CustomGateRule] = {}
        self._notes: OperatorNoteStore | None = None
        if self._db_path is not None:
            self._init_and_load_db()

    def bind_notes(self, notes_store: OperatorNoteStore) -> None:
        with self._lock:
            self._notes = notes_store

    def _connect(self) -> sqlite3.Connection:
        assert self._db_path is not None
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(str(self._db_path), check_same_thread=False)

    def _init_and_load_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS custom_gate_rules (
                    rule_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    condition_type TEXT NOT NULL,
                    condition_value TEXT NOT NULL,
                    action_type TEXT NOT NULL,
                    enabled INTEGER NOT NULL,
                    created_epoch_ms INTEGER NOT NULL
                )
                """
            )
            rows = conn.execute(
                """
                SELECT rule_id, name, condition_type, condition_value, action_type,
                       enabled, created_epoch_ms
                FROM custom_gate_rules
                ORDER BY created_epoch_ms ASC
                """
            ).fetchall()
            conn.commit()
        for row in rows:
            cond_raw = str(row[2])
            cond: GateRuleConditionType = (
                "plate_prefix"
                if cond_raw == "plate_prefix"
                else "after_hour_utc"
                if cond_raw == "after_hour_utc"
                else "event_type"
                if cond_raw == "event_type"
                else "country_not_in"
            )
            act_raw = str(row[4])
            act: GateRuleActionType = (
                "log_alert"
                if act_raw == "log_alert"
                else "hold_review"
                if act_raw == "hold_review"
                else "create_urgent_note"
            )
            rec = CustomGateRule(
                rule_id=str(row[0]),
                name=str(row[1]),
                condition_type=cond,
                condition_value=str(row[3]),
                action_type=act,
                enabled=bool(int(row[5])),
                created_epoch_ms=max(0, int(row[6])),
            )
            self._rules[rec.rule_id] = rec

    def _persist(self, rule: CustomGateRule) -> None:
        if self._db_path is None:
            return
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO custom_gate_rules (
                    rule_id, name, condition_type, condition_value, action_type,
                    enabled, created_epoch_ms
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(rule_id) DO UPDATE SET
                    name = excluded.name,
                    condition_type = excluded.condition_type,
                    condition_value = excluded.condition_value,
                    action_type = excluded.action_type,
                    enabled = excluded.enabled
                """,
                (
                    rule.rule_id,
                    rule.name,
                    rule.condition_type,
                    rule.condition_value,
                    rule.action_type,
                    1 if rule.enabled else 0,
                    rule.created_epoch_ms,
                ),
            )
            conn.commit()

    def default_config(self) -> dict[str, Any]:
        return {
            "stop_on_first_match": False,
        }

    def add_rule(
        self,
        *,
        name: str,
        condition_type: GateRuleConditionType,
        condition_value: str,
        action_type: GateRuleActionType = "create_urgent_note",
        enabled: bool = True,
    ) -> CustomGateRule:
        rule_id = f"RULE-{uuid.uuid4().hex[:6]}".upper()
        rule = CustomGateRule(
            rule_id=rule_id,
            name=name.strip() or rule_id,
            condition_type=condition_type,
            condition_value=condition_value.strip(),
            action_type=action_type,
            enabled=enabled,
            created_epoch_ms=int(time.time() * 1000),
        )
        with self._lock:
            self._rules[rule_id] = rule
            self._persist(rule)
            return rule

    def list_rules(self) -> tuple[CustomGateRule, ...]:
        with self._lock:
            return tuple(self._rules.values())

    def remove_rule(self, rule_id: str) -> bool:
        clean = rule_id.strip().upper()
        with self._lock:
            removed = self._rules.pop(clean, None) is not None
            if removed and self._db_path is not None:
                with self._connect() as conn:
                    conn.execute("DELETE FROM custom_gate_rules WHERE rule_id = ?", (clean,))
                    conn.commit()
            return removed

    def _matches(
        self,
        rule: CustomGateRule,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
    ) -> bool:
        if not rule.enabled:
            return False
        val = rule.condition_value.strip().upper()
        if rule.condition_type == "country_not_in":
            country = str(payload.get("country_code") or "").strip().upper()
            allowed = {item.strip() for item in val.split(",") if item.strip()}
            return bool(country) and country not in allowed
        if rule.condition_type == "plate_prefix":
            plate = str(payload.get("plate_text") or "").strip().upper()
            return bool(plate) and bool(val) and plate.startswith(val)
        if rule.condition_type == "after_hour_utc":
            threshold = int(val) if val.isdigit() else 22
            raw_ts = payload.get("timestamp_ms")
            if isinstance(raw_ts, int) and raw_ts > 0:
                hour = dt.datetime.fromtimestamp(raw_ts / 1000.0, tz=dt.UTC).hour
            else:
                hour = dt.datetime.now(tz=dt.UTC).hour
            return hour >= threshold
        return event_type.upper() == val

    def evaluate(
        self,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
        *,
        stop_on_first_match: bool = False,
    ) -> tuple[CustomGateRuleMatch, ...]:
        with self._lock:
            matches: list[CustomGateRuleMatch] = []
            plate = str(payload.get("plate_text") or "-")
            for rule in self._rules.values():
                if not self._matches(rule, event_type, payload):
                    continue
                summary = f"Rule '{rule.name}' triggered ({rule.action_type}) for {plate}"
                matches.append(
                    CustomGateRuleMatch(
                        rule_id=rule.rule_id,
                        rule_name=rule.name,
                        action_type=rule.action_type,
                        summary=summary,
                    )
                )
                if rule.action_type == "create_urgent_note" and self._notes is not None:
                    self._notes.add_note(
                        author="rule-engine",
                        plate_text=plate if plate != "-" else "",
                        priority="urgent",
                        content=summary,
                    )
                if stop_on_first_match:
                    break
            return tuple(matches)

    def handle_event(
        self,
        event_type: PluginEventType,
        payload: Mapping[str, Any],
        config: Mapping[str, Any],
    ) -> str | None:
        if event_type == "test_notification":
            return f"CustomGateRules ready ({len(self._rules)} rules)"
        matched = self.evaluate(
            event_type,
            payload,
            stop_on_first_match=bool(config.get("stop_on_first_match", False)),
        )
        if not matched:
            return None
        return "; ".join(m.summary for m in matched)


__all__ = [
    "CustomGateRule",
    "CustomGateRuleMatch",
    "CustomGateRulesPlugin",
    "GateRuleActionType",
    "GateRuleConditionType",
]
