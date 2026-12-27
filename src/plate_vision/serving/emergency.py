from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

EmergencyReason = Literal[
    "fire",
    "earthquake",
    "traffic_surge",
    "security_evacuation",
    "power_outage",
    "drill",
]


class EmergencyAuditEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    entry_id: str
    action: Literal["activate", "deactivate"]
    reason: EmergencyReason
    triggered_by: str
    note: str
    timestamp_epoch_ms: int = Field(ge=0)


class EmergencyModeState(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    active: bool
    reason: EmergencyReason | None = None
    barriers_locked_open: bool
    fee_waived: bool
    banner_message: str
    triggered_by: str
    activated_epoch_ms: int | None = None
    history: tuple[EmergencyAuditEntry, ...]


def _as_reason(raw: str) -> EmergencyReason:
    val = raw.strip().lower()
    if val == "earthquake":
        return "earthquake"
    if val == "traffic_surge":
        return "traffic_surge"
    if val == "security_evacuation":
        return "security_evacuation"
    if val == "power_outage":
        return "power_outage"
    if val == "drill":
        return "drill"
    return "fire"


class EmergencyEvacuationManager:
    """Dual-dialect persistent emergency evacuation and gate override manager."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS emergency_state ("
                    "singleton_id INTEGER PRIMARY KEY, "
                    "active INTEGER NOT NULL, "
                    "reason TEXT NOT NULL, "
                    "banner_message TEXT NOT NULL, "
                    "triggered_by TEXT NOT NULL, "
                    "activated_epoch_ms INTEGER"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS emergency_audit_log ("
                    "entry_id TEXT PRIMARY KEY, "
                    "action TEXT NOT NULL, "
                    "reason TEXT NOT NULL, "
                    "triggered_by TEXT NOT NULL, "
                    "note TEXT NOT NULL, "
                    "timestamp_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            row = conn.execute(
                "SELECT singleton_id FROM emergency_state WHERE singleton_id = 1;"
            ).fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO emergency_state "
                    "(singleton_id, active, reason, banner_message, triggered_by, "
                    "activated_epoch_ms) VALUES (1, 0, '', '', '', NULL);"
                )
            conn.commit()

    @property
    def is_active(self) -> bool:
        with self.engine.connection() as conn:
            row = conn.execute(
                "SELECT active FROM emergency_state WHERE singleton_id = 1;"
            ).fetchone()
        return bool(int(str(row[0]))) if row is not None else False

    def activate(
        self,
        *,
        reason: EmergencyReason,
        triggered_by: str,
        note: str = "",
        banner_message: str = "",
    ) -> EmergencyModeState:
        clean_actor = triggered_by.strip() or "admin"
        clean_note = note.strip()[:240]
        clean_banner = (
            banner_message.strip()[:200]
            or f"ACIL TAHLIYE MODU AKTIF ({reason.upper()}) - TUM BARIYERLER ACIK"
        )
        now_ms = int(time.time() * 1000)
        entry_id = f"emg-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE emergency_state SET active = 1, reason = ?, banner_message = ?, "
                    "triggered_by = ?, activated_epoch_ms = ? WHERE singleton_id = 1;"
                ),
                (reason, clean_banner, clean_actor, now_ms),
            )
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO emergency_audit_log "
                    "(entry_id, action, reason, triggered_by, note, timestamp_epoch_ms) "
                    "VALUES (?, 'activate', ?, ?, ?, ?);"
                ),
                (entry_id, reason, clean_actor, clean_note, now_ms),
            )
            conn.commit()
        return self.status()

    def deactivate(self, *, triggered_by: str, note: str = "") -> EmergencyModeState:
        clean_actor = triggered_by.strip() or "admin"
        clean_note = note.strip()[:240]
        now_ms = int(time.time() * 1000)
        entry_id = f"emg-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            row = conn.execute(
                "SELECT reason FROM emergency_state WHERE singleton_id = 1;"
            ).fetchone()
            prev_reason = _as_reason(str(row[0])) if row is not None and row[0] else "drill"
            conn.execute(
                "UPDATE emergency_state SET active = 0, reason = '', banner_message = '', "
                "triggered_by = '', activated_epoch_ms = NULL WHERE singleton_id = 1;"
            )
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO emergency_audit_log "
                    "(entry_id, action, reason, triggered_by, note, timestamp_epoch_ms) "
                    "VALUES (?, 'deactivate', ?, ?, ?, ?);"
                ),
                (entry_id, prev_reason, clean_actor, clean_note, now_ms),
            )
            conn.commit()
        return self.status()

    def status(self, *, history_limit: int = 30) -> EmergencyModeState:
        clamped = max(1, min(history_limit, 200))
        with self.engine.connection() as conn:
            srow = conn.execute(
                "SELECT active, reason, banner_message, triggered_by, activated_epoch_ms "
                "FROM emergency_state WHERE singleton_id = 1;"
            ).fetchone()
            hrows = conn.execute(
                self.engine.adapt_sql(
                    "SELECT entry_id, action, reason, triggered_by, note, timestamp_epoch_ms "
                    "FROM emergency_audit_log ORDER BY timestamp_epoch_ms DESC LIMIT ?;"
                ),
                (clamped,),
            ).fetchall()
        active = bool(int(str(srow[0]))) if srow is not None else False
        reason = _as_reason(str(srow[1])) if active and srow is not None and srow[1] else None
        banner = str(srow[2]) if srow is not None else ""
        actor = str(srow[3]) if srow is not None else ""
        activated_ms = (
            int(str(srow[4])) if active and srow is not None and srow[4] is not None else None
        )
        history = tuple(
            EmergencyAuditEntry(
                entry_id=str(r[0]),
                action="deactivate" if str(r[1]) == "deactivate" else "activate",
                reason=_as_reason(str(r[2])),
                triggered_by=str(r[3]),
                note=str(r[4]),
                timestamp_epoch_ms=max(0, int(str(r[5]))),
            )
            for r in hrows
        )
        return EmergencyModeState(
            active=active,
            reason=reason,
            barriers_locked_open=active,
            fee_waived=active,
            banner_message=banner,
            triggered_by=actor,
            activated_epoch_ms=activated_ms,
            history=history,
        )


__all__ = [
    "EmergencyAuditEntry",
    "EmergencyEvacuationManager",
    "EmergencyModeState",
    "EmergencyReason",
]
