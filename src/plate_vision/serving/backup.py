from __future__ import annotations

import io
import os
import sqlite3
import tempfile
import time
import uuid
import zipfile
from contextlib import closing
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field

from plate_vision import __version__
from plate_vision.utils.exceptions import InvalidInputError

SQLITE_MAGIC_HEADER = b"SQLite format 3\x00"

if TYPE_CHECKING:
    from plate_vision.serving.state import ServingState


class DatabaseFileDiagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    path: str
    exists: bool
    size_bytes: int = Field(ge=0)
    table_counts: dict[str, int]


class SystemDiagnosticsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    service: str
    version: str
    inference_backend: str
    active_parking_sessions: int = Field(ge=0)
    closed_parking_sessions: int = Field(ge=0)
    registered_cameras: int = Field(ge=0)
    watchlist_entries: int = Field(ge=0)
    active_learning_queued: int = Field(ge=0)
    realtime_events_total: int = Field(ge=0)
    databases: tuple[DatabaseFileDiagnostic, ...]


class DatabaseIntegrityItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    path: str
    exists: bool
    integrity_ok: bool
    detail: str


class DatabaseIntegrityReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    checked_epoch_ms: int
    all_ok: bool
    items: tuple[DatabaseIntegrityItem, ...]


class SnapshotRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    snapshot_name: str
    db_name: str
    path: str
    size_bytes: int = Field(ge=0)
    created_epoch_ms: int = Field(ge=0)


def _configured_db_paths(state: ServingState) -> list[tuple[str, Path]]:
    candidates: list[tuple[str, Path | None]] = [
        ("audit", state.config.audit_sqlite_path),
        ("domain", state.config.domain_sqlite_path),
        ("auth", state.config.auth_sqlite_path),
    ]
    return [(name, path) for name, path in candidates if path is not None]


def _inspect_sqlite_file(name: str, db_path: Path) -> DatabaseFileDiagnostic:
    if not db_path.exists():
        return DatabaseFileDiagnostic(
            name=name,
            path=str(db_path),
            exists=False,
            size_bytes=0,
            table_counts={},
        )
    table_counts: dict[str, int] = {}
    with closing(sqlite3.connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%';"
        ).fetchall()
        for row in rows:
            tbl = str(row[0])
            escaped = tbl.replace('"', '""')
            count_row = conn.execute(f'SELECT COUNT(*) FROM "{escaped}";').fetchone()
            table_counts[tbl] = int(count_row[0]) if count_row is not None else 0
    return DatabaseFileDiagnostic(
        name=name,
        path=str(db_path),
        exists=True,
        size_bytes=db_path.stat().st_size,
        table_counts=table_counts,
    )


def collect_system_diagnostics(state: ServingState) -> SystemDiagnosticsResponse:
    databases = tuple(
        _inspect_sqlite_file(name, db_path) for name, db_path in _configured_db_paths(state)
    )
    return SystemDiagnosticsResponse(
        service="plate-vision",
        version=__version__,
        inference_backend=state.config.inference_backend,
        active_parking_sessions=len(state.parking.active_sessions()),
        closed_parking_sessions=len(state.parking.closed_sessions()),
        registered_cameras=len(state.cameras.list_cameras()),
        watchlist_entries=len(state.watchlist.list_entries()),
        active_learning_queued=state.active_learning_queue.size,
        realtime_events_total=state.event_hub.last_event_id,
        databases=databases,
    )


def build_sqlite_backup_zip_bytes(state: ServingState) -> bytes:
    diagnostics = collect_system_diagnostics(state)
    buf = io.BytesIO()
    with (
        tempfile.TemporaryDirectory() as tmp_dir,
        zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf,
    ):
        zf.writestr("manifest.json", diagnostics.model_dump_json(indent=2))
        tmp_root = Path(tmp_dir)
        for name, db_path in _configured_db_paths(state):
            if not db_path.exists():
                continue
            snapshot_path = tmp_root / f"{name}.db"
            with (
                closing(sqlite3.connect(db_path)) as src_conn,
                closing(sqlite3.connect(snapshot_path)) as dst_conn,
            ):
                src_conn.backup(dst_conn)
            zf.write(snapshot_path, arcname=f"sqlite/{name}.db")
        wl_path = state.config.watchlist_json_path
        if wl_path is not None and wl_path.exists():
            zf.write(wl_path, arcname="watchlist.json")
    return buf.getvalue()


def resolve_snapshot_dir(state: ServingState) -> Path:
    configured = _configured_db_paths(state)
    if configured:
        return configured[0][1].parent / "snapshots"
    return Path("artifacts/snapshots")


def resolve_configured_db_path(state: ServingState, db_name: str) -> Path:
    clean = db_name.strip().lower()
    mapping = dict(_configured_db_paths(state))
    target = mapping.get(clean)
    if target is None:
        raise InvalidInputError(
            f"SQLite database is not configured for target: {clean}",
            details={"db_name": db_name},
        )
    return target


def run_db_integrity_check(state: ServingState) -> DatabaseIntegrityReport:
    items: list[DatabaseIntegrityItem] = []
    for name, db_path in _configured_db_paths(state):
        if not db_path.exists():
            items.append(
                DatabaseIntegrityItem(
                    name=name,
                    path=str(db_path),
                    exists=False,
                    integrity_ok=True,
                    detail="File not initialized yet",
                )
            )
            continue
        try:
            with closing(sqlite3.connect(db_path)) as conn:
                row = conn.execute("PRAGMA integrity_check;").fetchone()
            detail = str(row[0]) if row is not None else "unknown"
            items.append(
                DatabaseIntegrityItem(
                    name=name,
                    path=str(db_path),
                    exists=True,
                    integrity_ok=(detail.lower() == "ok"),
                    detail=detail,
                )
            )
        except sqlite3.Error as exc:
            items.append(
                DatabaseIntegrityItem(
                    name=name,
                    path=str(db_path),
                    exists=True,
                    integrity_ok=False,
                    detail=str(exc),
                )
            )
    all_ok = all(item.integrity_ok for item in items)
    return DatabaseIntegrityReport(
        checked_epoch_ms=int(time.time() * 1000),
        all_ok=all_ok,
        items=tuple(items),
    )


def create_sqlite_snapshot(
    source_path: Path,
    snapshot_dir: Path,
    *,
    db_name: str = "domain",
    max_snapshots: int = 5,
) -> SnapshotRecord:
    if not source_path.exists():
        raise InvalidInputError(
            f"Source SQLite database does not exist: {source_path}",
            details={"db_name": db_name, "path": str(source_path)},
        )
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    now_ms = int(time.time() * 1000)
    filename = f"{db_name}_{now_ms}_{uuid.uuid4().hex[:6]}.db"
    dest_path = snapshot_dir / filename
    with (
        closing(sqlite3.connect(source_path)) as src_conn,
        closing(sqlite3.connect(dest_path)) as dst_conn,
    ):
        src_conn.backup(dst_conn)

    keep = max(1, int(max_snapshots))
    existing = sorted(
        snapshot_dir.glob(f"{db_name}_*.db"),
        key=lambda p: (p.stat().st_mtime, p.name),
        reverse=True,
    )
    for stale in existing[keep:]:
        stale.unlink(missing_ok=True)

    return SnapshotRecord(
        snapshot_name=filename,
        db_name=db_name,
        path=str(dest_path),
        size_bytes=dest_path.stat().st_size,
        created_epoch_ms=now_ms,
    )


def list_sqlite_snapshots(snapshot_dir: Path) -> tuple[SnapshotRecord, ...]:
    if not snapshot_dir.exists():
        return ()
    files = sorted(
        snapshot_dir.glob("*.db"),
        key=lambda p: (p.stat().st_mtime, p.name),
        reverse=True,
    )
    records: list[SnapshotRecord] = []
    for path in files:
        stem = path.stem
        db_name = stem.split("_", 1)[0] if "_" in stem else "sqlite"
        stat = path.stat()
        records.append(
            SnapshotRecord(
                snapshot_name=path.name,
                db_name=db_name,
                path=str(path),
                size_bytes=stat.st_size,
                created_epoch_ms=int(stat.st_mtime * 1000),
            )
        )
    return tuple(records)


def restore_sqlite_backup_bytes(target_path: Path, raw_bytes: bytes) -> int:
    if len(raw_bytes) < 100 or raw_bytes[:16] != SQLITE_MAGIC_HEADER:
        raise InvalidInputError("Invalid SQLite database file header")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".restore_",
        suffix=".db",
        dir=str(target_path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw_bytes)
        try:
            with closing(sqlite3.connect(tmp_path)) as src_conn:
                row = src_conn.execute("PRAGMA integrity_check;").fetchone()
                result = str(row[0]) if row is not None else ""
                if result.lower() != "ok":
                    raise InvalidInputError(f"SQLite backup failed integrity check: {result}")
                with closing(sqlite3.connect(target_path)) as dst_conn:
                    src_conn.backup(dst_conn)
        except sqlite3.Error as exc:
            raise InvalidInputError(f"Corrupt SQLite backup failed integrity check: {exc}") from exc
    finally:
        tmp_path.unlink(missing_ok=True)
    return target_path.stat().st_size


__all__ = [
    "SQLITE_MAGIC_HEADER",
    "DatabaseFileDiagnostic",
    "DatabaseIntegrityItem",
    "DatabaseIntegrityReport",
    "SnapshotRecord",
    "SystemDiagnosticsResponse",
    "build_sqlite_backup_zip_bytes",
    "collect_system_diagnostics",
    "create_sqlite_snapshot",
    "list_sqlite_snapshots",
    "resolve_configured_db_path",
    "resolve_snapshot_dir",
    "restore_sqlite_backup_bytes",
    "run_db_integrity_check",
]
