from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

AssetType = Literal[
    "barrier",
    "anpr_camera",
    "led_board",
    "ev_charger",
    "ticket_kiosk",
    "loop_sensor",
]
TicketPriority = Literal["low", "medium", "high", "critical"]
MaintenanceTicketStatus = Literal["open", "assigned", "waiting_parts", "resolved"]


class AssetMaintenanceTicket(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ticket_id: str
    asset_code: str
    asset_type: AssetType
    title: str
    priority: TicketPriority
    status: MaintenanceTicketStatus
    technician: str
    next_pm_date: str
    created_epoch_ms: int = Field(ge=0)
    resolved_epoch_ms: int | None = None


class AssetMaintenanceSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    open_count: int = Field(ge=0)
    assigned_count: int = Field(ge=0)
    waiting_parts_count: int = Field(ge=0)
    resolved_count: int = Field(ge=0)
    avg_mttr_minutes: float = Field(ge=0.0)
    tickets: tuple[AssetMaintenanceTicket, ...]


def _as_asset_type(raw: str) -> AssetType:
    val = raw.strip().lower()
    if val == "anpr_camera":
        return "anpr_camera"
    if val == "led_board":
        return "led_board"
    if val == "ev_charger":
        return "ev_charger"
    if val == "ticket_kiosk":
        return "ticket_kiosk"
    if val == "loop_sensor":
        return "loop_sensor"
    return "barrier"


def _as_priority(raw: str) -> TicketPriority:
    val = raw.strip().lower()
    if val == "low":
        return "low"
    if val == "high":
        return "high"
    if val == "critical":
        return "critical"
    return "medium"


def _as_status(raw: str) -> MaintenanceTicketStatus:
    val = raw.strip().lower()
    if val == "assigned":
        return "assigned"
    if val == "waiting_parts":
        return "waiting_parts"
    if val == "resolved":
        return "resolved"
    return "open"


class AssetMaintenanceManager:
    """Dual-dialect facility hardware fault and preventive maintenance ticket manager."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS asset_maintenance_tickets ("
                    "ticket_id TEXT PRIMARY KEY, "
                    "asset_code TEXT NOT NULL, "
                    "asset_type TEXT NOT NULL, "
                    "title TEXT NOT NULL, "
                    "priority TEXT NOT NULL, "
                    "status TEXT NOT NULL, "
                    "technician TEXT NOT NULL, "
                    "next_pm_date TEXT NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL, "
                    "resolved_epoch_ms INTEGER"
                    ");"
                )
            )
            conn.commit()

    @staticmethod
    def _row_to_ticket(row: tuple[object, ...]) -> AssetMaintenanceTicket:
        resolved_raw = row[9]
        return AssetMaintenanceTicket(
            ticket_id=str(row[0]),
            asset_code=str(row[1]),
            asset_type=_as_asset_type(str(row[2])),
            title=str(row[3]),
            priority=_as_priority(str(row[4])),
            status=_as_status(str(row[5])),
            technician=str(row[6]),
            next_pm_date=str(row[7]),
            created_epoch_ms=max(0, int(str(row[8]))),
            resolved_epoch_ms=int(str(resolved_raw)) if resolved_raw is not None else None,
        )

    def create_ticket(
        self,
        *,
        asset_code: str,
        asset_type: AssetType,
        title: str,
        priority: TicketPriority = "medium",
        next_pm_date: str = "",
        created_epoch_ms: int | None = None,
    ) -> AssetMaintenanceTicket:
        clean_code = asset_code.strip().upper()[:32]
        clean_title = title.strip()[:160]
        if not clean_code or not clean_title:
            raise InvalidInputError("asset_code and title must not be empty")
        clean_pm = next_pm_date.strip()[:20]
        now_ms = int(time.time() * 1000) if created_epoch_ms is None else created_epoch_ms
        ticket_id = f"mnt-{uuid.uuid4().hex[:10]}"
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO asset_maintenance_tickets "
                    "(ticket_id, asset_code, asset_type, title, priority, status, technician, "
                    "next_pm_date, created_epoch_ms, resolved_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?, 'open', '', ?, ?, NULL);"
                ),
                (ticket_id, clean_code, asset_type, clean_title, priority, clean_pm, now_ms),
            )
            conn.commit()
        return AssetMaintenanceTicket(
            ticket_id=ticket_id,
            asset_code=clean_code,
            asset_type=asset_type,
            title=clean_title,
            priority=priority,
            status="open",
            technician="",
            next_pm_date=clean_pm,
            created_epoch_ms=now_ms,
            resolved_epoch_ms=None,
        )

    def update_ticket(
        self,
        ticket_id: str,
        *,
        status: MaintenanceTicketStatus,
        technician: str = "",
        next_pm_date: str = "",
        now_epoch_ms: int | None = None,
    ) -> AssetMaintenanceTicket:
        clean_id = ticket_id.strip()
        now_ms = int(time.time() * 1000) if now_epoch_ms is None else now_epoch_ms
        with self._lock, self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT ticket_id, asset_code, asset_type, title, priority, status, "
                    "technician, next_pm_date, created_epoch_ms, resolved_epoch_ms "
                    "FROM asset_maintenance_tickets WHERE ticket_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
            if row is None:
                raise InvalidInputError(f"Unknown maintenance ticket: {clean_id}")
            current = self._row_to_ticket(tuple(row))
            new_tech = technician.strip()[:60] or current.technician
            new_pm = next_pm_date.strip()[:20] or current.next_pm_date
            resolved_ms = now_ms if status == "resolved" else current.resolved_epoch_ms
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE asset_maintenance_tickets "
                    "SET status = ?, technician = ?, next_pm_date = ?, resolved_epoch_ms = ? "
                    "WHERE ticket_id = ?;"
                ),
                (status, new_tech, new_pm, resolved_ms, clean_id),
            )
            conn.commit()
            updated = conn.execute(
                self.engine.adapt_sql(
                    "SELECT ticket_id, asset_code, asset_type, title, priority, status, "
                    "technician, next_pm_date, created_epoch_ms, resolved_epoch_ms "
                    "FROM asset_maintenance_tickets WHERE ticket_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
        assert updated is not None
        return self._row_to_ticket(tuple(updated))

    def summary(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> AssetMaintenanceSummary:
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            rows = conn.execute(
                "SELECT ticket_id, asset_code, asset_type, title, priority, status, "
                "technician, next_pm_date, created_epoch_ms, resolved_epoch_ms "
                "FROM asset_maintenance_tickets ORDER BY created_epoch_ms DESC;"
            ).fetchall()
        all_tickets = tuple(self._row_to_ticket(tuple(r)) for r in rows)
        status_filter = (status or "").strip().lower()
        filtered = tuple(t for t in all_tickets if not status_filter or t.status == status_filter)[
            :clamped
        ]
        resolved_durations = [
            max(0.0, (t.resolved_epoch_ms - t.created_epoch_ms) / 60_000.0)
            for t in all_tickets
            if t.status == "resolved" and t.resolved_epoch_ms is not None
        ]
        avg_mttr = (
            round(sum(resolved_durations) / len(resolved_durations), 2)
            if resolved_durations
            else 0.0
        )
        return AssetMaintenanceSummary(
            open_count=sum(1 for t in all_tickets if t.status == "open"),
            assigned_count=sum(1 for t in all_tickets if t.status == "assigned"),
            waiting_parts_count=sum(1 for t in all_tickets if t.status == "waiting_parts"),
            resolved_count=sum(1 for t in all_tickets if t.status == "resolved"),
            avg_mttr_minutes=avg_mttr,
            tickets=filtered,
        )


__all__ = [
    "AssetMaintenanceManager",
    "AssetMaintenanceSummary",
    "AssetMaintenanceTicket",
    "AssetType",
    "MaintenanceTicketStatus",
    "TicketPriority",
]
