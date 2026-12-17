from __future__ import annotations

import csv
import hashlib
import io
import json
import sqlite3
import threading
import time
from collections import OrderedDict
from contextlib import closing
from typing import TYPE_CHECKING, Generic, Protocol, TypeVar, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import ConfigurationError, DataIOError, InvalidInputError

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from plate_vision.db.engine import DatabaseEngine

T = TypeVar("T")


def compute_payload_sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


class PredictionAuditRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    payload_sha256: str = Field(min_length=64, max_length=64)
    country_code: str = Field(min_length=2)
    plate_texts: tuple[str, ...]
    confidences: tuple[float, ...]
    latency_ms: float = Field(ge=0.0)
    cached: bool
    timestamp_epoch_ms: int = Field(ge=0)


class AuditStorageSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_records: int = Field(ge=0)
    unique_plates: int = Field(ge=0)
    total_plates_detected: int = Field(ge=0)
    cached_records: int = Field(ge=0)
    cache_hit_rate: float = Field(ge=0.0, le=1.0)
    mean_latency_ms: float = Field(ge=0.0)
    country_counts: dict[str, int] = Field(default_factory=dict)


def search_audit_records(
    records: Sequence[PredictionAuditRecord],
    plate_query: str,
    *,
    country_code: str | None = None,
    limit: int = 50,
) -> tuple[PredictionAuditRecord, ...]:
    if limit <= 0:
        return ()
    needle = plate_query.strip().upper()
    target_country = (
        country_code.strip().upper() if country_code is not None and country_code.strip() else None
    )
    matched: list[PredictionAuditRecord] = []
    for record in records:
        if target_country is not None and record.country_code.strip().upper() != target_country:
            continue
        if needle and not any(needle in plate.upper() for plate in record.plate_texts):
            continue
        matched.append(record)
    return tuple(matched[-limit:])


def summarize_audit_records(records: Sequence[PredictionAuditRecord]) -> AuditStorageSummary:
    total_records = len(records)
    if total_records == 0:
        return AuditStorageSummary(
            total_records=0,
            unique_plates=0,
            total_plates_detected=0,
            cached_records=0,
            cache_hit_rate=0.0,
            mean_latency_ms=0.0,
            country_counts={},
        )
    unique_plate_set: set[str] = set()
    total_plates_detected = 0
    cached_records = 0
    total_latency_ms = 0.0
    country_totals: dict[str, int] = {}
    for record in records:
        total_latency_ms += record.latency_ms
        if record.cached:
            cached_records += 1
        code = record.country_code.strip().upper()
        country_totals[code] = country_totals.get(code, 0) + 1
        total_plates_detected += len(record.plate_texts)
        for plate in record.plate_texts:
            normalized = plate.strip().upper()
            if normalized:
                unique_plate_set.add(normalized)
    sorted_countries = {k: country_totals[k] for k in sorted(country_totals)}
    return AuditStorageSummary(
        total_records=total_records,
        unique_plates=len(unique_plate_set),
        total_plates_detected=total_plates_detected,
        cached_records=cached_records,
        cache_hit_rate=round(cached_records / total_records, 4),
        mean_latency_ms=round(total_latency_ms / total_records, 4),
        country_counts=sorted_countries,
    )


def format_audit_records_csv(records: Sequence[PredictionAuditRecord]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "timestamp_epoch_ms",
            "country_code",
            "plate_texts",
            "confidences",
            "latency_ms",
            "cached",
            "payload_sha256",
        ]
    )
    for record in records:
        writer.writerow(
            [
                str(record.timestamp_epoch_ms),
                record.country_code,
                ";".join(record.plate_texts),
                ";".join(f"{conf:.4f}" for conf in record.confidences),
                f"{record.latency_ms:.4f}",
                "true" if record.cached else "false",
                record.payload_sha256,
            ]
        )
    return buffer.getvalue()


@runtime_checkable
class PredictionStorageProtocol(Protocol):
    def save(self, record: PredictionAuditRecord) -> None: ...

    def list_records(self, limit: int | None = None) -> tuple[PredictionAuditRecord, ...]: ...


class InMemoryPredictionStore:
    def __init__(self, max_records: int = 10_000) -> None:
        if max_records < 1:
            raise ConfigurationError(
                "max_records must be >= 1",
                details={"max_records": max_records},
            )
        self.max_records = max_records
        self._records: list[PredictionAuditRecord] = []
        self._lock = threading.Lock()

    def save(self, record: PredictionAuditRecord) -> None:
        with self._lock:
            if len(self._records) >= self.max_records:
                self._records.pop(0)
            self._records.append(record)

    def list_records(self, limit: int | None = None) -> tuple[PredictionAuditRecord, ...]:
        with self._lock:
            if limit is None:
                return tuple(self._records)
            if limit <= 0:
                return ()
            return tuple(self._records[-limit:])

    def search_by_plate(
        self,
        plate_query: str,
        *,
        country_code: str | None = None,
        limit: int = 50,
    ) -> tuple[PredictionAuditRecord, ...]:
        with self._lock:
            snapshot = tuple(self._records)
        return search_audit_records(
            snapshot,
            plate_query,
            country_code=country_code,
            limit=limit,
        )

    def summarize(self) -> AuditStorageSummary:
        with self._lock:
            snapshot = tuple(self._records)
        return summarize_audit_records(snapshot)

    def prune_older_than(self, cutoff_epoch_ms: int) -> int:
        if cutoff_epoch_ms < 0:
            raise InvalidInputError(
                "cutoff_epoch_ms must be non-negative",
                details={"cutoff_epoch_ms": cutoff_epoch_ms},
            )
        with self._lock:
            before_count = len(self._records)
            self._records = [r for r in self._records if r.timestamp_epoch_ms >= cutoff_epoch_ms]
            return before_count - len(self._records)


class LocalJsonlPredictionStore:
    def __init__(self, file_path: Path) -> None:
        self.file_path = file_path

    def save(self, record: PredictionAuditRecord) -> None:
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            serialized = json.dumps(record.model_dump(mode="json"), sort_keys=True)
            with self.file_path.open("a", encoding="utf-8") as handle:
                handle.write(serialized + "\n")
        except OSError as exc:
            raise DataIOError(
                f"Failed to write prediction audit record to {self.file_path}",
                details={"path": str(self.file_path), "reason": str(exc)},
            ) from exc

    def list_records(self, limit: int | None = None) -> tuple[PredictionAuditRecord, ...]:
        if not self.file_path.exists():
            return ()
        try:
            lines = [
                line.strip()
                for line in self.file_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
        except OSError as exc:
            raise DataIOError(
                f"Failed to read prediction audit records from {self.file_path}",
                details={"path": str(self.file_path), "reason": str(exc)},
            ) from exc
        records = [PredictionAuditRecord.model_validate(json.loads(line)) for line in lines]
        if limit is None:
            return tuple(records)
        if limit <= 0:
            return ()
        return tuple(records[-limit:])

    def search_by_plate(
        self,
        plate_query: str,
        *,
        country_code: str | None = None,
        limit: int = 50,
    ) -> tuple[PredictionAuditRecord, ...]:
        return search_audit_records(
            self.list_records(),
            plate_query,
            country_code=country_code,
            limit=limit,
        )

    def summarize(self) -> AuditStorageSummary:
        return summarize_audit_records(self.list_records())

    def prune_older_than(self, cutoff_epoch_ms: int) -> int:
        if cutoff_epoch_ms < 0:
            raise InvalidInputError(
                "cutoff_epoch_ms must be non-negative",
                details={"cutoff_epoch_ms": cutoff_epoch_ms},
            )
        if not self.file_path.exists():
            return 0
        all_records = self.list_records()
        kept_records = [r for r in all_records if r.timestamp_epoch_ms >= cutoff_epoch_ms]
        deleted_count = len(all_records) - len(kept_records)
        if deleted_count == 0:
            return 0
        tmp_path = self.file_path.with_suffix(f"{self.file_path.suffix}.tmp")
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            lines = [
                json.dumps(record.model_dump(mode="json"), sort_keys=True) + "\n"
                for record in kept_records
            ]
            tmp_path.write_text("".join(lines), encoding="utf-8")
            tmp_path.replace(self.file_path)
        except OSError as exc:
            raise DataIOError(
                f"Failed to prune prediction audit records in {self.file_path}",
                details={"path": str(self.file_path), "reason": str(exc)},
            ) from exc
        return deleted_count


class SqlitePredictionStore:
    def __init__(self, db_path: Path, max_records: int = 100_000) -> None:
        if max_records < 1:
            raise ConfigurationError(
                "max_records must be >= 1",
                details={"max_records": max_records},
            )
        self.db_path = db_path
        self.max_records = max_records
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS prediction_audit ("
                    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "payload_sha256 TEXT NOT NULL, "
                    "country_code TEXT NOT NULL, "
                    "plate_texts_json TEXT NOT NULL, "
                    "confidences_json TEXT NOT NULL, "
                    "latency_ms REAL NOT NULL, "
                    "cached INTEGER NOT NULL, "
                    "timestamp_epoch_ms INTEGER NOT NULL"
                    ");"
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_prediction_audit_country "
                    "ON prediction_audit(country_code, id);"
                )
                conn.commit()
        except (OSError, sqlite3.Error) as exc:
            raise DataIOError(
                f"Failed to initialize SQLite audit store at {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    @staticmethod
    def _row_to_record(row: tuple[object, ...]) -> PredictionAuditRecord:
        return PredictionAuditRecord(
            payload_sha256=str(row[0]),
            country_code=str(row[1]),
            plate_texts=tuple(str(item) for item in json.loads(str(row[2]))),
            confidences=tuple(float(item) for item in json.loads(str(row[3]))),
            latency_ms=float(str(row[4])),
            cached=bool(int(str(row[5]))),
            timestamp_epoch_ms=int(str(row[6])),
        )

    def save(self, record: PredictionAuditRecord) -> None:
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "INSERT INTO prediction_audit ("
                    "payload_sha256, country_code, plate_texts_json, confidences_json, "
                    "latency_ms, cached, timestamp_epoch_ms"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?);",
                    (
                        record.payload_sha256,
                        record.country_code,
                        json.dumps(list(record.plate_texts)),
                        json.dumps(list(record.confidences)),
                        record.latency_ms,
                        int(record.cached),
                        record.timestamp_epoch_ms,
                    ),
                )
                count_row = conn.execute("SELECT COUNT(*) FROM prediction_audit;").fetchone()
                total = int(count_row[0]) if count_row is not None else 0
                if total > self.max_records:
                    excess = total - self.max_records
                    conn.execute(
                        "DELETE FROM prediction_audit WHERE id IN ("
                        "SELECT id FROM prediction_audit ORDER BY id ASC LIMIT ?"
                        ");",
                        (excess,),
                    )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to save prediction audit record to {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    def list_records(self, limit: int | None = None) -> tuple[PredictionAuditRecord, ...]:
        if limit is not None and limit <= 0:
            return ()
        base_cols = (
            "payload_sha256, country_code, plate_texts_json, confidences_json, "
            "latency_ms, cached, timestamp_epoch_ms"
        )
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                if limit is None:
                    rows = conn.execute(
                        f"SELECT {base_cols} FROM prediction_audit ORDER BY id ASC;"
                    ).fetchall()
                else:
                    rows = list(
                        reversed(
                            conn.execute(
                                f"SELECT {base_cols} FROM prediction_audit "
                                "ORDER BY id DESC LIMIT ?;",
                                (limit,),
                            ).fetchall()
                        )
                    )
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to query prediction audit records from {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc
        return tuple(self._row_to_record(row) for row in rows)

    def query_by_country(
        self,
        country_code: str,
        limit: int = 50,
    ) -> tuple[PredictionAuditRecord, ...]:
        if limit <= 0:
            return ()
        base_cols = (
            "payload_sha256, country_code, plate_texts_json, confidences_json, "
            "latency_ms, cached, timestamp_epoch_ms"
        )
        target_code = country_code.strip().upper()
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                rows = list(
                    reversed(
                        conn.execute(
                            f"SELECT {base_cols} FROM prediction_audit "
                            "WHERE country_code = ? ORDER BY id DESC LIMIT ?;",
                            (target_code, limit),
                        ).fetchall()
                    )
                )
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to query prediction audit records by country from {self.db_path}",
                details={
                    "path": str(self.db_path),
                    "country_code": target_code,
                    "reason": str(exc),
                },
            ) from exc
        return tuple(self._row_to_record(row) for row in rows)

    def count(self) -> int:
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                row = conn.execute("SELECT COUNT(*) FROM prediction_audit;").fetchone()
                return int(row[0]) if row is not None else 0
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to count prediction audit records in {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    def search_by_plate(
        self,
        plate_query: str,
        *,
        country_code: str | None = None,
        limit: int = 50,
    ) -> tuple[PredictionAuditRecord, ...]:
        if limit <= 0:
            return ()
        target_country = (
            country_code.strip().upper()
            if country_code is not None and country_code.strip()
            else None
        )
        base_records = (
            self.query_by_country(target_country, limit=self.max_records)
            if target_country is not None
            else self.list_records()
        )
        return search_audit_records(
            base_records,
            plate_query,
            country_code=target_country,
            limit=limit,
        )

    def summarize(self) -> AuditStorageSummary:
        return summarize_audit_records(self.list_records())

    def prune_older_than(self, cutoff_epoch_ms: int) -> int:
        if cutoff_epoch_ms < 0:
            raise InvalidInputError(
                "cutoff_epoch_ms must be non-negative",
                details={"cutoff_epoch_ms": cutoff_epoch_ms},
            )
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                cursor = conn.execute(
                    "DELETE FROM prediction_audit WHERE timestamp_epoch_ms < ?;",
                    (cutoff_epoch_ms,),
                )
                conn.commit()
                return int(cursor.rowcount) if cursor.rowcount is not None else 0
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to prune prediction audit records in {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc


class DatabasePredictionStore:
    """Dual-dialect (PostgreSQL + SQLite) prediction audit store backed by DatabaseEngine."""

    def __init__(self, engine: DatabaseEngine, max_records: int = 100_000) -> None:
        if max_records < 1:
            raise ConfigurationError(
                "max_records must be >= 1",
                details={"max_records": max_records},
            )
        self.engine = engine
        self.max_records = max_records
        self._lock = threading.Lock()
        try:
            with self.engine.connection() as conn:
                conn.execute(
                    self.engine.adapt_ddl(
                        "CREATE TABLE IF NOT EXISTS audit_predictions ("
                        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                        "payload_sha256 TEXT NOT NULL, "
                        "country_code TEXT NOT NULL, "
                        "plate_texts_json TEXT NOT NULL, "
                        "confidences_json TEXT NOT NULL, "
                        "latency_ms REAL NOT NULL, "
                        "cached INTEGER NOT NULL, "
                        "timestamp_epoch_ms INTEGER NOT NULL"
                        ");"
                    )
                )
                conn.execute(
                    self.engine.adapt_ddl(
                        "CREATE INDEX IF NOT EXISTS idx_audit_pred_country "
                        "ON audit_predictions (country_code, id);"
                    )
                )
                conn.commit()
        except (OSError, sqlite3.Error) as exc:
            raise DataIOError(
                "Failed to initialize DatabasePredictionStore",
                details={"reason": str(exc)},
            ) from exc

    def save(self, record: PredictionAuditRecord) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO audit_predictions ("
                    "payload_sha256, country_code, plate_texts_json, confidences_json, "
                    "latency_ms, cached, timestamp_epoch_ms"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?);"
                ),
                (
                    record.payload_sha256,
                    record.country_code,
                    json.dumps(list(record.plate_texts)),
                    json.dumps(list(record.confidences)),
                    record.latency_ms,
                    int(record.cached),
                    record.timestamp_epoch_ms,
                ),
            )
            conn.commit()

    def list_records(self, limit: int | None = None) -> tuple[PredictionAuditRecord, ...]:
        if limit is not None and limit <= 0:
            return ()
        cols = (
            "payload_sha256, country_code, plate_texts_json, confidences_json, "
            "latency_ms, cached, timestamp_epoch_ms"
        )
        with self.engine.connection() as conn:
            if limit is None:
                rows = conn.execute(
                    f"SELECT {cols} FROM audit_predictions ORDER BY id ASC;"
                ).fetchall()
            else:
                rows = list(
                    reversed(
                        conn.execute(
                            self.engine.adapt_sql(
                                f"SELECT {cols} FROM audit_predictions ORDER BY id DESC LIMIT ?;"
                            ),
                            (limit,),
                        ).fetchall()
                    )
                )
        return tuple(SqlitePredictionStore._row_to_record(tuple(row)) for row in rows)

    def search_by_plate(
        self,
        plate_query: str,
        *,
        country_code: str | None = None,
        limit: int = 50,
    ) -> tuple[PredictionAuditRecord, ...]:
        return search_audit_records(
            self.list_records(limit=self.max_records),
            plate_query,
            country_code=country_code,
            limit=limit,
        )

    def summarize(self) -> AuditStorageSummary:
        return summarize_audit_records(self.list_records(limit=self.max_records))

    def prune_older_than(self, cutoff_epoch_ms: int) -> int:
        if cutoff_epoch_ms < 0:
            raise InvalidInputError(
                "cutoff_epoch_ms must be non-negative",
                details={"cutoff_epoch_ms": cutoff_epoch_ms},
            )
        with self._lock, self.engine.connection() as conn:
            before_row = conn.execute("SELECT COUNT(*) FROM audit_predictions;").fetchone()
            before_count = int(before_row[0]) if before_row is not None else 0
            conn.execute(
                self.engine.adapt_sql(
                    "DELETE FROM audit_predictions WHERE timestamp_epoch_ms < ?;"
                ),
                (cutoff_epoch_ms,),
            )
            after_row = conn.execute("SELECT COUNT(*) FROM audit_predictions;").fetchone()
            after_count = int(after_row[0]) if after_row is not None else 0
            conn.commit()
        return max(0, before_count - after_count)


class PredictionCache(Generic[T]):
    def __init__(self, max_entries: int = 256) -> None:
        if max_entries < 1:
            raise ConfigurationError(
                "max_entries must be >= 1",
                details={"max_entries": max_entries},
            )
        self.max_entries = max_entries
        self._entries: OrderedDict[str, T] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> T | None:
        with self._lock:
            if key not in self._entries:
                self.misses += 1
                return None
            self._entries.move_to_end(key)
            self.hits += 1
            return self._entries[key]

    def put(self, key: str, value: T) -> None:
        with self._lock:
            if key in self._entries:
                self._entries.move_to_end(key)
            self._entries[key] = value
            while len(self._entries) > self.max_entries:
                self._entries.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self.hits = 0
            self.misses = 0

    @property
    def size(self) -> int:
        with self._lock:
            return len(self._entries)


def build_audit_record(
    payload_bytes: bytes,
    *,
    country_code: str,
    plate_texts: tuple[str, ...],
    confidences: tuple[float, ...],
    latency_ms: float,
    cached: bool,
) -> PredictionAuditRecord:
    return PredictionAuditRecord(
        payload_sha256=compute_payload_sha256(payload_bytes),
        country_code=country_code,
        plate_texts=plate_texts,
        confidences=confidences,
        latency_ms=round(max(0.0, latency_ms), 4),
        cached=cached,
        timestamp_epoch_ms=int(time.time() * 1000),
    )


__all__ = [
    "AuditStorageSummary",
    "DatabasePredictionStore",
    "InMemoryPredictionStore",
    "LocalJsonlPredictionStore",
    "PredictionAuditRecord",
    "PredictionCache",
    "PredictionStorageProtocol",
    "SqlitePredictionStore",
    "build_audit_record",
    "compute_payload_sha256",
    "format_audit_records_csv",
    "search_audit_records",
    "summarize_audit_records",
]
