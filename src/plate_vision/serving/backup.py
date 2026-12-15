from __future__ import annotations

import io
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field

from plate_vision import __version__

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


__all__ = [
    "DatabaseFileDiagnostic",
    "SystemDiagnosticsResponse",
    "build_sqlite_backup_zip_bytes",
    "collect_system_diagnostics",
]
