from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine


class SurgePricingRule(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str
    name: str
    min_occupancy_pct: float = Field(ge=0.0, le=100.0)
    multiplier: float = Field(ge=1.0, le=5.0)
    event_tag: str
    active: bool
    created_epoch_ms: int = Field(ge=0)


class SurgeQuoteResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    base_hourly_rate: float = Field(gt=0.0)
    hours: float = Field(gt=0.0)
    occupancy_pct: float = Field(ge=0.0, le=100.0)
    event_tag: str
    applied_rule_name: str
    multiplier: float = Field(ge=1.0)
    base_total: float = Field(ge=0.0)
    final_total: float = Field(ge=0.0)


class SurgePricingSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_rules: int = Field(ge=0)
    active_rules: int = Field(ge=0)
    rules: tuple[SurgePricingRule, ...]


class DynamicSurgePricingEngine:
    """Dual-dialect occupancy and event-based dynamic surge pricing engine."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema_and_seed()

    def _ensure_schema_and_seed(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS surge_pricing_rules ("
                    "rule_id TEXT PRIMARY KEY, "
                    "name TEXT NOT NULL, "
                    "min_occupancy_pct REAL NOT NULL, "
                    "multiplier REAL NOT NULL, "
                    "event_tag TEXT NOT NULL, "
                    "active INTEGER NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            row = conn.execute("SELECT COUNT(*) FROM surge_pricing_rules;").fetchone()
            if int(row[0] if row is not None else 0) == 0:
                now_ms = int(time.time() * 1000)
                sql = self.engine.adapt_sql(
                    "INSERT INTO surge_pricing_rules "
                    "(rule_id, name, min_occupancy_pct, multiplier, event_tag, active, "
                    "created_epoch_ms) VALUES (?, ?, ?, ?, '', 1, ?);"
                )
                conn.execute(sql, ("srg-occ80", "Yuksek Doluluk %80+", 80.0, 1.25, now_ms))
                conn.execute(sql, ("srg-occ92", "Kritik Doluluk %92+", 92.0, 1.5, now_ms))
            conn.commit()

    @staticmethod
    def _row_to_rule(row: tuple[object, ...]) -> SurgePricingRule:
        return SurgePricingRule(
            rule_id=str(row[0]),
            name=str(row[1]),
            min_occupancy_pct=float(str(row[2])),
            multiplier=float(str(row[3])),
            event_tag=str(row[4]),
            active=bool(int(str(row[5]))),
            created_epoch_ms=max(0, int(str(row[6]))),
        )

    def create_rule(
        self,
        *,
        name: str,
        min_occupancy_pct: float,
        multiplier: float,
        event_tag: str = "",
    ) -> SurgePricingRule:
        clean_name = name.strip()
        if not clean_name:
            raise InvalidInputError("name must not be empty")
        if min_occupancy_pct < 0.0 or min_occupancy_pct > 100.0:
            raise InvalidInputError("min_occupancy_pct must be in [0, 100]")
        if multiplier < 1.0 or multiplier > 5.0:
            raise InvalidInputError("multiplier must be in [1.0, 5.0]")
        clean_tag = event_tag.strip().lower()[:40]
        rule_id = f"srg-{uuid.uuid4().hex[:8]}"
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO surge_pricing_rules "
                    "(rule_id, name, min_occupancy_pct, multiplier, event_tag, active, "
                    "created_epoch_ms) VALUES (?, ?, ?, ?, ?, 1, ?);"
                ),
                (rule_id, clean_name, min_occupancy_pct, multiplier, clean_tag, now_ms),
            )
            conn.commit()
        return SurgePricingRule(
            rule_id=rule_id,
            name=clean_name,
            min_occupancy_pct=min_occupancy_pct,
            multiplier=multiplier,
            event_tag=clean_tag,
            active=True,
            created_epoch_ms=now_ms,
        )

    def toggle_rule(self, rule_id: str, *, active: bool) -> SurgePricingRule:
        clean_id = rule_id.strip()
        with self._lock, self.engine.connection() as conn:
            exists = conn.execute(
                self.engine.adapt_sql("SELECT rule_id FROM surge_pricing_rules WHERE rule_id = ?;"),
                (clean_id,),
            ).fetchone()
            if exists is None:
                raise InvalidInputError(f"Unknown surge rule: {clean_id}")
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE surge_pricing_rules SET active = ? WHERE rule_id = ?;"
                ),
                (1 if active else 0, clean_id),
            )
            conn.commit()
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT rule_id, name, min_occupancy_pct, multiplier, event_tag, "
                    "active, created_epoch_ms FROM surge_pricing_rules WHERE rule_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
        assert row is not None
        return self._row_to_rule(tuple(row))

    def summary(self) -> SurgePricingSummary:
        with self.engine.connection() as conn:
            rows = conn.execute(
                "SELECT rule_id, name, min_occupancy_pct, multiplier, event_tag, "
                "active, created_epoch_ms FROM surge_pricing_rules "
                "ORDER BY multiplier DESC, min_occupancy_pct DESC;"
            ).fetchall()
        rules = tuple(self._row_to_rule(tuple(r)) for r in rows)
        return SurgePricingSummary(
            total_rules=len(rules),
            active_rules=sum(1 for r in rules if r.active),
            rules=rules,
        )

    def quote_price(
        self,
        *,
        base_hourly_rate: float,
        hours: float,
        occupancy_pct: float,
        event_tag: str = "",
    ) -> SurgeQuoteResult:
        if base_hourly_rate <= 0.0 or hours <= 0.0:
            raise InvalidInputError("base_hourly_rate and hours must be > 0")
        clamped_occ = max(0.0, min(100.0, occupancy_pct))
        clean_tag = event_tag.strip().lower()
        rules = self.summary().rules
        best_rule: SurgePricingRule | None = None
        for rule in rules:
            if not rule.active:
                continue
            if clamped_occ < rule.min_occupancy_pct:
                continue
            if rule.event_tag and rule.event_tag != clean_tag:
                continue
            if best_rule is None or rule.multiplier > best_rule.multiplier:
                best_rule = rule
        mult = best_rule.multiplier if best_rule is not None else 1.0
        applied_name = best_rule.name if best_rule is not None else "Standart Tarife"
        base_total = round(base_hourly_rate * hours, 2)
        final_total = round(base_total * mult, 2)
        return SurgeQuoteResult(
            base_hourly_rate=base_hourly_rate,
            hours=hours,
            occupancy_pct=clamped_occ,
            event_tag=clean_tag,
            applied_rule_name=applied_name,
            multiplier=mult,
            base_total=base_total,
            final_total=final_total,
        )


__all__ = [
    "DynamicSurgePricingEngine",
    "SurgePricingRule",
    "SurgePricingSummary",
    "SurgeQuoteResult",
]
