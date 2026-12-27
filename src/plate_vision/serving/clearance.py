from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

VehicleClass = Literal["sedan", "suv", "van", "motorcycle", "truck", "lpg_vehicle"]
ClearanceAction = Literal["allow_indoor", "redirect_outdoor", "deny"]


class ClearancePolicyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    max_height_cm: int = Field(ge=100, le=500)
    block_lpg_indoor: bool
    block_trucks_indoor: bool
    outdoor_zone_label: str


class ClearanceCheckRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    check_id: str
    plate_text: str
    vehicle_class: VehicleClass
    height_cm: int = Field(ge=50)
    has_lpg: bool
    action: ClearanceAction
    reason: str
    target_zone: str
    checked_epoch_ms: int = Field(ge=0)


class ClearanceSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    policy: ClearancePolicyConfig
    total_checks: int = Field(ge=0)
    allowed_count: int = Field(ge=0)
    redirected_count: int = Field(ge=0)
    denied_count: int = Field(ge=0)
    checks: tuple[ClearanceCheckRecord, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_vehicle_class(raw: str) -> VehicleClass:
    val = raw.strip().lower()
    if val == "suv":
        return "suv"
    if val == "van":
        return "van"
    if val == "motorcycle":
        return "motorcycle"
    if val == "truck":
        return "truck"
    if val == "lpg_vehicle":
        return "lpg_vehicle"
    return "sedan"


def _as_action(raw: str) -> ClearanceAction:
    val = raw.strip().lower()
    if val == "redirect_outdoor":
        return "redirect_outdoor"
    if val == "deny":
        return "deny"
    return "allow_indoor"


class VehicleClearanceGuard:
    """Dual-dialect vehicle height clearance and LPG indoor garage guard."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS clearance_policy ("
                    "singleton_id INTEGER PRIMARY KEY, "
                    "max_height_cm INTEGER NOT NULL, "
                    "block_lpg_indoor INTEGER NOT NULL, "
                    "block_trucks_indoor INTEGER NOT NULL, "
                    "outdoor_zone_label TEXT NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS clearance_checks ("
                    "check_id TEXT PRIMARY KEY, "
                    "plate_text TEXT NOT NULL, "
                    "vehicle_class TEXT NOT NULL, "
                    "height_cm INTEGER NOT NULL, "
                    "has_lpg INTEGER NOT NULL, "
                    "action TEXT NOT NULL, "
                    "reason TEXT NOT NULL, "
                    "target_zone TEXT NOT NULL, "
                    "checked_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            row = conn.execute(
                "SELECT singleton_id FROM clearance_policy WHERE singleton_id = 1;"
            ).fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO clearance_policy "
                    "(singleton_id, max_height_cm, block_lpg_indoor, block_trucks_indoor, "
                    "outdoor_zone_label) VALUES (1, 210, 1, 1, 'Acik Otopark');"
                )
            conn.commit()

    def get_policy(self) -> ClearancePolicyConfig:
        with self.engine.connection() as conn:
            row = conn.execute(
                "SELECT max_height_cm, block_lpg_indoor, block_trucks_indoor, outdoor_zone_label "
                "FROM clearance_policy WHERE singleton_id = 1;"
            ).fetchone()
        if row is None:
            return ClearancePolicyConfig(
                max_height_cm=210,
                block_lpg_indoor=True,
                block_trucks_indoor=True,
                outdoor_zone_label="Acik Otopark",
            )
        return ClearancePolicyConfig(
            max_height_cm=int(str(row[0])),
            block_lpg_indoor=bool(int(str(row[1]))),
            block_trucks_indoor=bool(int(str(row[2]))),
            outdoor_zone_label=str(row[3]),
        )

    def update_policy(
        self,
        *,
        max_height_cm: int,
        block_lpg_indoor: bool,
        block_trucks_indoor: bool,
        outdoor_zone_label: str = "Acik Otopark",
    ) -> ClearancePolicyConfig:
        if max_height_cm < 100 or max_height_cm > 500:
            raise InvalidInputError("max_height_cm must be between 100 and 500")
        clean_label = outdoor_zone_label.strip()[:60] or "Acik Otopark"
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE clearance_policy SET max_height_cm = ?, block_lpg_indoor = ?, "
                    "block_trucks_indoor = ?, outdoor_zone_label = ? WHERE singleton_id = 1;"
                ),
                (
                    max_height_cm,
                    1 if block_lpg_indoor else 0,
                    1 if block_trucks_indoor else 0,
                    clean_label,
                ),
            )
            conn.commit()
        return self.get_policy()

    def evaluate_entry(
        self,
        *,
        plate_text: str,
        vehicle_class: VehicleClass,
        height_cm: int,
        has_lpg: bool = False,
    ) -> ClearanceCheckRecord:
        clean_plate = _normalize_plate(plate_text)
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must have at least 2 characters")
        if height_cm < 50:
            raise InvalidInputError("height_cm must be >= 50")
        policy = self.get_policy()
        lpg_flag = has_lpg or vehicle_class == "lpg_vehicle"

        if height_cm > policy.max_height_cm + 80:
            action: ClearanceAction = "deny"
            reason = f"height_exceeds_critical_limit ({height_cm}cm)"
            target_zone = "DENIED"
        elif lpg_flag and policy.block_lpg_indoor:
            action = "redirect_outdoor"
            reason = "lpg_prohibited_indoor"
            target_zone = policy.outdoor_zone_label
        elif height_cm > policy.max_height_cm:
            action = "redirect_outdoor"
            reason = f"over_height ({height_cm}cm > {policy.max_height_cm}cm)"
            target_zone = policy.outdoor_zone_label
        elif vehicle_class == "truck" and policy.block_trucks_indoor:
            action = "redirect_outdoor"
            reason = "truck_restricted_indoor"
            target_zone = policy.outdoor_zone_label
        else:
            action = "allow_indoor"
            reason = "clearance_ok"
            target_zone = "Kapali Otopark"

        check_id = f"clr-{uuid.uuid4().hex[:10]}"
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO clearance_checks "
                    "(check_id, plate_text, vehicle_class, height_cm, has_lpg, action, "
                    "reason, target_zone, checked_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);"
                ),
                (
                    check_id,
                    clean_plate,
                    vehicle_class,
                    height_cm,
                    1 if lpg_flag else 0,
                    action,
                    reason,
                    target_zone,
                    now_ms,
                ),
            )
            conn.commit()
        return ClearanceCheckRecord(
            check_id=check_id,
            plate_text=clean_plate,
            vehicle_class=vehicle_class,
            height_cm=height_cm,
            has_lpg=lpg_flag,
            action=action,
            reason=reason,
            target_zone=target_zone,
            checked_epoch_ms=now_ms,
        )

    def summary(self, *, limit: int = 40) -> ClearanceSummary:
        clamped = max(1, min(limit, 200))
        policy = self.get_policy()
        with self.engine.connection() as conn:
            rows = conn.execute(
                self.engine.adapt_sql(
                    "SELECT check_id, plate_text, vehicle_class, height_cm, has_lpg, "
                    "action, reason, target_zone, checked_epoch_ms "
                    "FROM clearance_checks ORDER BY checked_epoch_ms DESC LIMIT ?;"
                ),
                (clamped,),
            ).fetchall()
            all_actions = conn.execute("SELECT action FROM clearance_checks;").fetchall()
        checks = tuple(
            ClearanceCheckRecord(
                check_id=str(r[0]),
                plate_text=str(r[1]),
                vehicle_class=_as_vehicle_class(str(r[2])),
                height_cm=max(50, int(str(r[3]))),
                has_lpg=bool(int(str(r[4]))),
                action=_as_action(str(r[5])),
                reason=str(r[6]),
                target_zone=str(r[7]),
                checked_epoch_ms=max(0, int(str(r[8]))),
            )
            for r in rows
        )
        actions = [str(r[0]) for r in all_actions]
        return ClearanceSummary(
            policy=policy,
            total_checks=len(actions),
            allowed_count=sum(1 for a in actions if a == "allow_indoor"),
            redirected_count=sum(1 for a in actions if a == "redirect_outdoor"),
            denied_count=sum(1 for a in actions if a == "deny"),
            checks=checks,
        )


__all__ = [
    "ClearanceAction",
    "ClearanceCheckRecord",
    "ClearancePolicyConfig",
    "ClearanceSummary",
    "VehicleClass",
    "VehicleClearanceGuard",
]
