from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.storage import (
    PredictionAuditRecord,
    PredictionStorageProtocol,
    SqlitePredictionStore,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from plate_vision.serving.incidents import (
        IncidentManager,
        IncidentSeverity,
        IncidentStatus,
        SecurityIncidentReport,
    )
    from plate_vision.serving.tickets import ParkingTicketManager, ParkingTicketRecord, TicketStatus

T = TypeVar("T")


class PageMeta(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_items: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    has_next: bool
    has_prev: bool


def paginate_items(
    items: Sequence[T],
    *,
    page: int = 1,
    page_size: int = 20,
) -> tuple[tuple[T, ...], PageMeta]:
    safe_page = max(1, int(page))
    safe_size = max(1, min(100, int(page_size)))
    total = len(items)
    total_pages = math.ceil(total / safe_size) if total > 0 else 0
    offset = (safe_page - 1) * safe_size
    sliced = tuple(items[offset : offset + safe_size])
    meta = PageMeta(
        page=safe_page,
        page_size=safe_size,
        total_items=total,
        total_pages=total_pages,
        has_next=(total_pages > 0 and safe_page < total_pages),
        has_prev=(safe_page > 1 and total_pages > 0),
    )
    return sliced, meta


def _build_page_meta(*, total: int, page: int, page_size: int) -> PageMeta:
    safe_page = max(1, int(page))
    safe_size = max(1, min(100, int(page_size)))
    total_pages = math.ceil(total / safe_size) if total > 0 else 0
    return PageMeta(
        page=safe_page,
        page_size=safe_size,
        total_items=total,
        total_pages=total_pages,
        has_next=(total_pages > 0 and safe_page < total_pages),
        has_prev=(safe_page > 1 and total_pages > 0),
    )


def ensure_query_indexes(
    *,
    domain_db_path: Path | None = None,
    audit_db_path: Path | None = None,
) -> tuple[str, ...]:
    created: list[str] = []
    domain_specs: tuple[tuple[str, str, str], ...] = (
        (
            "parking_tickets",
            "idx_tickets_plate_status",
            "CREATE INDEX IF NOT EXISTS idx_tickets_plate_status "
            "ON parking_tickets (plate_text, status, issued_epoch_ms DESC)",
        ),
        (
            "security_incidents",
            "idx_incidents_status_sev",
            "CREATE INDEX IF NOT EXISTS idx_incidents_status_sev "
            "ON security_incidents (status, severity, created_epoch_ms DESC)",
        ),
        (
            "operator_notes",
            "idx_notes_priority_ts",
            "CREATE INDEX IF NOT EXISTS idx_notes_priority_ts "
            "ON operator_notes (priority, created_epoch_ms DESC)",
        ),
    )
    if domain_db_path is not None and domain_db_path.exists():
        with sqlite3.connect(str(domain_db_path), check_same_thread=False) as conn:
            tables = {
                str(r[0])
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            for table_name, idx_name, ddl in domain_specs:
                if table_name in tables:
                    conn.execute(ddl)
                    created.append(idx_name)
            conn.commit()

    if audit_db_path is not None and audit_db_path.exists():
        with sqlite3.connect(str(audit_db_path), check_same_thread=False) as conn:
            tables = {
                str(r[0])
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            if "prediction_audit" in tables:
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_prediction_audit_country_ts "
                    "ON prediction_audit (country_code, timestamp_epoch_ms DESC)"
                )
                created.append("idx_prediction_audit_country_ts")
            conn.commit()
    return tuple(created)


def query_audit_sql(
    storage: PredictionStorageProtocol,
    *,
    plate_query: str = "",
    country_code: str = "",
    from_epoch_ms: int | None = None,
    to_epoch_ms: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[tuple[PredictionAuditRecord, ...], PageMeta]:
    needle = plate_query.strip().upper()
    country = country_code.strip().upper()
    safe_page = max(1, int(page))
    safe_size = max(1, min(100, int(page_size)))

    if isinstance(storage, SqlitePredictionStore):
        clauses: list[str] = []
        params: list[Any] = []
        if country:
            clauses.append("country_code = ?")
            params.append(country)
        if needle:
            clauses.append("UPPER(plate_texts_json) LIKE ?")
            params.append(f"%{needle}%")
        if from_epoch_ms is not None:
            clauses.append("timestamp_epoch_ms >= ?")
            params.append(int(from_epoch_ms))
        if to_epoch_ms is not None:
            clauses.append("timestamp_epoch_ms <= ?")
            params.append(int(to_epoch_ms))
        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        offset = (safe_page - 1) * safe_size
        with sqlite3.connect(str(storage.db_path), check_same_thread=False) as conn:
            total_row = conn.execute(
                f"SELECT COUNT(*) FROM prediction_audit{where_sql}",
                tuple(params),
            ).fetchone()
            total = int(total_row[0]) if total_row is not None else 0
            rows = conn.execute(
                "SELECT payload_sha256, country_code, plate_texts_json, confidences_json, "
                f"latency_ms, cached, timestamp_epoch_ms FROM prediction_audit{where_sql} "
                "ORDER BY id DESC LIMIT ? OFFSET ?",
                (*params, safe_size, offset),
            ).fetchall()
        records = tuple(
            PredictionAuditRecord(
                payload_sha256=str(r[0]),
                country_code=str(r[1]),
                plate_texts=tuple(str(p) for p in json.loads(str(r[2]))),
                confidences=tuple(float(c) for c in json.loads(str(r[3]))),
                latency_ms=float(r[4]),
                cached=bool(int(r[5])),
                timestamp_epoch_ms=int(r[6]),
            )
            for r in rows
        )
        return records, _build_page_meta(total=total, page=safe_page, page_size=safe_size)

    all_recs = list(reversed(storage.list_records(limit=10_000)))
    filtered = [
        rec
        for rec in all_recs
        if (not country or rec.country_code.upper() == country)
        and (not needle or any(needle in p.upper() for p in rec.plate_texts))
        and (from_epoch_ms is None or rec.timestamp_epoch_ms >= from_epoch_ms)
        and (to_epoch_ms is None or rec.timestamp_epoch_ms <= to_epoch_ms)
    ]
    return paginate_items(filtered, page=safe_page, page_size=safe_size)


def query_tickets_sql(
    manager: ParkingTicketManager,
    *,
    plate_query: str = "",
    status: TicketStatus | None = None,
    zone_id: str = "",
    page: int = 1,
    page_size: int = 20,
) -> tuple[tuple[ParkingTicketRecord, ...], PageMeta]:
    from plate_vision.serving.tickets import ParkingTicketRecord

    needle = plate_query.strip().upper()
    zone = zone_id.strip().upper()
    safe_page = max(1, int(page))
    safe_size = max(1, min(100, int(page_size)))

    db_path = getattr(manager, "_db_path", None)
    if isinstance(db_path, Path) and db_path.exists():
        clauses: list[str] = []
        params: list[Any] = []
        if needle:
            clauses.append("(plate_text LIKE ? OR ticket_code LIKE ?)")
            params.extend((f"%{needle}%", f"%{needle}%"))
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        if zone:
            clauses.append("zone_id = ?")
            params.append(zone)
        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        offset = (safe_page - 1) * safe_size
        with sqlite3.connect(str(db_path), check_same_thread=False) as conn:
            total_row = conn.execute(
                f"SELECT COUNT(*) FROM parking_tickets{where_sql}",
                tuple(params),
            ).fetchone()
            total = int(total_row[0]) if total_row is not None else 0
            rows = conn.execute(
                "SELECT ticket_code, plate_text, country_code, zone_id, issued_epoch_ms, "
                f"status, closed_epoch_ms, fee_amount, currency FROM parking_tickets{where_sql} "
                "ORDER BY issued_epoch_ms DESC LIMIT ? OFFSET ?",
                (*params, safe_size, offset),
            ).fetchall()
        items = tuple(
            ParkingTicketRecord(
                ticket_code=str(r[0]),
                plate_text=str(r[1]),
                country_code=str(r[2]),
                zone_id=str(r[3]),
                issued_epoch_ms=max(0, int(r[4])),
                status="closed" if str(r[5]) == "closed" else "active",
                closed_epoch_ms=int(r[6]) if r[6] is not None else None,
                fee_amount=max(0.0, float(r[7])),
                currency=str(r[8]),
            )
            for r in rows
        )
        return items, _build_page_meta(total=total, page=safe_page, page_size=safe_size)

    filtered = [
        t
        for t in manager.list_tickets(limit=1000)
        if (not needle or needle in t.plate_text or needle in t.ticket_code)
        and (status is None or t.status == status)
        and (not zone or t.zone_id == zone)
    ]
    return paginate_items(filtered, page=safe_page, page_size=safe_size)


def query_incidents_sql(
    manager: IncidentManager,
    *,
    plate_query: str = "",
    status: IncidentStatus | None = None,
    severity: IncidentSeverity | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[tuple[SecurityIncidentReport, ...], PageMeta]:
    from plate_vision.serving.incidents import SecurityIncidentReport

    needle = plate_query.strip().upper()
    safe_page = max(1, int(page))
    safe_size = max(1, min(100, int(page_size)))

    db_path = getattr(manager, "_db_path", None)
    if isinstance(db_path, Path) and db_path.exists():
        clauses: list[str] = []
        params: list[Any] = []
        if needle:
            clauses.append("(plate_text LIKE ? OR description LIKE ?)")
            params.extend((f"%{needle}%", f"%{needle}%"))
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        if severity is not None:
            clauses.append("severity = ?")
            params.append(severity)
        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        offset = (safe_page - 1) * safe_size
        with sqlite3.connect(str(db_path), check_same_thread=False) as conn:
            total_row = conn.execute(
                f"SELECT COUNT(*) FROM security_incidents{where_sql}",
                tuple(params),
            ).fetchone()
            total = int(total_row[0]) if total_row is not None else 0
            rows = conn.execute(
                "SELECT incident_id, plate_text, country_code, category, severity, status, "
                "reported_by, description, camera_id, created_epoch_ms, resolved_epoch_ms, "
                f"resolution_note FROM security_incidents{where_sql} "
                "ORDER BY created_epoch_ms DESC LIMIT ? OFFSET ?",
                (*params, safe_size, offset),
            ).fetchall()
        items = []
        for r in rows:
            sev_raw = str(r[4])
            sev: IncidentSeverity = (
                "critical"
                if sev_raw == "critical"
                else "high"
                if sev_raw == "high"
                else "medium"
                if sev_raw == "medium"
                else "low"
            )
            items.append(
                SecurityIncidentReport(
                    incident_id=str(r[0]),
                    plate_text=str(r[1]),
                    country_code=str(r[2]),
                    category=str(r[3]),
                    severity=sev,
                    status="resolved" if str(r[5]) == "resolved" else "open",
                    reported_by=str(r[6]),
                    description=str(r[7]),
                    camera_id=str(r[8]),
                    created_epoch_ms=max(0, int(r[9])),
                    resolved_epoch_ms=int(r[10]) if r[10] is not None else None,
                    resolution_note=str(r[11]),
                )
            )
        return tuple(items), _build_page_meta(total=total, page=safe_page, page_size=safe_size)

    filtered = [
        inc
        for inc in manager.list_incidents(status=status, limit=1000)
        if (not needle or needle in inc.plate_text or needle in inc.description.upper())
        and (severity is None or inc.severity == severity)
    ]
    return paginate_items(filtered, page=safe_page, page_size=safe_size)


__all__ = [
    "PageMeta",
    "ensure_query_indexes",
    "paginate_items",
    "query_audit_sql",
    "query_incidents_sql",
    "query_tickets_sql",
]
