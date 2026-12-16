import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

IncidentSeverity = Literal["low", "medium", "high", "critical"]
IncidentStatus = Literal["open", "resolved"]


class SecurityIncidentReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    incident_id: str
    plate_text: str
    country_code: str
    category: str
    severity: IncidentSeverity
    status: IncidentStatus
    reported_by: str
    description: str
    camera_id: str
    created_epoch_ms: int = Field(ge=0)
    resolved_epoch_ms: int | None = None
    resolution_note: str = ""


class IncidentManager:
    """Thread-safe SQLite store for security incident reports and printable resolution logs."""

    def __init__(self, db_path: str | Path | None = None, *, max_records: int = 300) -> None:
        self._lock = threading.RLock()
        self._db_path: Path | None = Path(db_path) if db_path is not None else None
        self._max_records = max(20, int(max_records))
        self._records: dict[str, SecurityIncidentReport] = {}
        self._order: list[str] = []
        if self._db_path is not None:
            self._init_and_load_db()

    def _connect(self) -> sqlite3.Connection:
        assert self._db_path is not None
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(str(self._db_path), check_same_thread=False)

    def _init_and_load_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS security_incidents (
                    incident_id TEXT PRIMARY KEY,
                    plate_text TEXT NOT NULL,
                    country_code TEXT NOT NULL,
                    category TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    status TEXT NOT NULL,
                    reported_by TEXT NOT NULL,
                    description TEXT NOT NULL,
                    camera_id TEXT NOT NULL,
                    created_epoch_ms INTEGER NOT NULL,
                    resolved_epoch_ms INTEGER,
                    resolution_note TEXT NOT NULL
                )
                """
            )
            rows = conn.execute(
                """
                SELECT incident_id, plate_text, country_code, category, severity, status,
                       reported_by, description, camera_id, created_epoch_ms,
                       resolved_epoch_ms, resolution_note
                FROM security_incidents
                ORDER BY created_epoch_ms ASC
                """
            ).fetchall()
            conn.commit()
        for row in rows:
            sev_raw = str(row[4])
            sev: IncidentSeverity = (
                "critical"
                if sev_raw == "critical"
                else "high"
                if sev_raw == "high"
                else "medium"
                if sev_raw == "medium"
                else "low"
            )
            st: IncidentStatus = "resolved" if str(row[5]) == "resolved" else "open"
            rec = SecurityIncidentReport(
                incident_id=str(row[0]),
                plate_text=str(row[1]),
                country_code=str(row[2]),
                category=str(row[3]),
                severity=sev,
                status=st,
                reported_by=str(row[6]),
                description=str(row[7]),
                camera_id=str(row[8]),
                created_epoch_ms=max(0, int(row[9])),
                resolved_epoch_ms=int(row[10]) if row[10] is not None else None,
                resolution_note=str(row[11]),
            )
            self._records[rec.incident_id] = rec
            self._order.append(rec.incident_id)

    def _persist(self, rec: SecurityIncidentReport) -> None:
        if self._db_path is None:
            return
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO security_incidents (
                    incident_id, plate_text, country_code, category, severity, status,
                    reported_by, description, camera_id, created_epoch_ms,
                    resolved_epoch_ms, resolution_note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(incident_id) DO UPDATE SET
                    status = excluded.status,
                    resolved_epoch_ms = excluded.resolved_epoch_ms,
                    resolution_note = excluded.resolution_note
                """,
                (
                    rec.incident_id,
                    rec.plate_text,
                    rec.country_code,
                    rec.category,
                    rec.severity,
                    rec.status,
                    rec.reported_by,
                    rec.description,
                    rec.camera_id,
                    rec.created_epoch_ms,
                    rec.resolved_epoch_ms,
                    rec.resolution_note,
                ),
            )
            conn.commit()

    def create_incident(
        self,
        *,
        plate_text: str = "",
        country_code: str = "TR",
        category: str = "gate_incident",
        severity: IncidentSeverity = "medium",
        reported_by: str = "operator",
        description: str,
        camera_id: str = "gate-main",
    ) -> SecurityIncidentReport:
        clean_desc = description.strip()
        if not clean_desc:
            raise InvalidInputError("Incident description must not be empty.")
        iid = f"INC-{uuid.uuid4().hex[:6]}".upper()
        rec = SecurityIncidentReport(
            incident_id=iid,
            plate_text=plate_text.strip().upper(),
            country_code=country_code.strip().upper() or "TR",
            category=category.strip() or "gate_incident",
            severity=severity,
            status="open",
            reported_by=reported_by.strip() or "operator",
            description=clean_desc,
            camera_id=camera_id.strip() or "gate-main",
            created_epoch_ms=int(time.time() * 1000),
        )
        with self._lock:
            self._records[iid] = rec
            self._order.append(iid)
            if len(self._order) > self._max_records:
                dropped = self._order.pop(0)
                self._records.pop(dropped, None)
            self._persist(rec)
            return rec

    def resolve_incident(
        self,
        incident_id: str,
        *,
        resolution_note: str = "",
    ) -> SecurityIncidentReport:
        clean = incident_id.strip().upper()
        with self._lock:
            rec = self._records.get(clean)
            if rec is None:
                raise InvalidInputError(
                    f"Unknown incident_id: {incident_id}",
                    details={"incident_id": incident_id},
                )
            updated = rec.model_copy(
                update={
                    "status": "resolved",
                    "resolved_epoch_ms": int(time.time() * 1000),
                    "resolution_note": resolution_note.strip() or "Resolved by operator",
                }
            )
            self._records[clean] = updated
            self._persist(updated)
            return updated

    def list_incidents(
        self,
        *,
        status: IncidentStatus | None = None,
        limit: int = 50,
    ) -> tuple[SecurityIncidentReport, ...]:
        bounded = max(1, int(limit))
        with self._lock:
            items = [
                self._records[iid]
                for iid in reversed(self._order)
                if iid in self._records and (status is None or self._records[iid].status == status)
            ]
            return tuple(items[:bounded])


__all__ = [
    "IncidentManager",
    "IncidentSeverity",
    "IncidentStatus",
    "SecurityIncidentReport",
]
