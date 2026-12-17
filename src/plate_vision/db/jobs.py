from __future__ import annotations

import json
import threading
import time
import uuid
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from collections.abc import Callable

    from plate_vision.db.engine import DatabaseEngine

JobStatus = Literal["pending", "running", "completed", "failed", "dead_letter"]


class BackgroundJobRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    job_id: str
    job_type: str
    payload: dict[str, Any]
    status: JobStatus
    attempts: int
    max_attempts: int
    next_run_epoch_ms: int
    last_error: str
    result_summary: str
    created_epoch_ms: int
    updated_epoch_ms: int


class JobQueueStats(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    pending: int
    running: int
    completed: int
    failed: int
    dead_letter: int
    total: int


class JobQueueManager:
    """Persistent DB-backed background job queue with exponential backoff and dead-lettering."""

    def __init__(self, engine: DatabaseEngine, *, base_backoff_ms: int = 1000) -> None:
        if base_backoff_ms < 0:
            msg = "base_backoff_ms must be >= 0"
            raise ValueError(msg)
        self.engine = engine
        self.base_backoff_ms = base_backoff_ms
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS background_jobs ("
                    "job_id TEXT PRIMARY KEY, "
                    "job_type TEXT NOT NULL, "
                    "payload_json TEXT NOT NULL, "
                    "status TEXT NOT NULL, "
                    "attempts INTEGER NOT NULL, "
                    "max_attempts INTEGER NOT NULL, "
                    "next_run_epoch_ms INTEGER NOT NULL, "
                    "last_error TEXT NOT NULL, "
                    "result_summary TEXT NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL, "
                    "updated_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE INDEX IF NOT EXISTS idx_jobs_status_next_run "
                    "ON background_jobs (status, next_run_epoch_ms ASC);"
                )
            )
            conn.commit()

    @staticmethod
    def _parse_status(raw_status: str) -> JobStatus:
        if raw_status == "running":
            return "running"
        if raw_status == "completed":
            return "completed"
        if raw_status == "failed":
            return "failed"
        if raw_status == "dead_letter":
            return "dead_letter"
        return "pending"

    @classmethod
    def _row_to_record(cls, row: tuple[object, ...]) -> BackgroundJobRecord:
        payload_raw = json.loads(str(row[2])) if row[2] else {}
        payload_dict = payload_raw if isinstance(payload_raw, dict) else {}
        return BackgroundJobRecord(
            job_id=str(row[0]),
            job_type=str(row[1]),
            payload={str(k): v for k, v in payload_dict.items()},
            status=cls._parse_status(str(row[3])),
            attempts=int(str(row[4])),
            max_attempts=int(str(row[5])),
            next_run_epoch_ms=int(str(row[6])),
            last_error=str(row[7]),
            result_summary=str(row[8]),
            created_epoch_ms=int(str(row[9])),
            updated_epoch_ms=int(str(row[10])),
        )

    def enqueue(
        self,
        job_type: str,
        payload: dict[str, Any] | None = None,
        *,
        max_attempts: int = 3,
        delay_ms: int = 0,
        now_epoch_ms: int | None = None,
    ) -> BackgroundJobRecord:
        clean_type = job_type.strip()
        if not clean_type:
            raise InvalidInputError("job_type must not be empty")
        if max_attempts < 1:
            raise InvalidInputError(
                "max_attempts must be >= 1", details={"max_attempts": max_attempts}
            )
        if delay_ms < 0:
            raise InvalidInputError("delay_ms must be >= 0", details={"delay_ms": delay_ms})

        now_ms = int(time.time() * 1000) if now_epoch_ms is None else now_epoch_ms
        job_id = f"job-{uuid.uuid4().hex[:12]}"
        payload_json = json.dumps(payload or {}, sort_keys=True)
        record = BackgroundJobRecord(
            job_id=job_id,
            job_type=clean_type,
            payload=dict(payload or {}),
            status="pending",
            attempts=0,
            max_attempts=max_attempts,
            next_run_epoch_ms=now_ms + delay_ms,
            last_error="",
            result_summary="",
            created_epoch_ms=now_ms,
            updated_epoch_ms=now_ms,
        )
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO background_jobs ("
                    "job_id, job_type, payload_json, status, attempts, max_attempts, "
                    "next_run_epoch_ms, last_error, result_summary, created_epoch_ms, "
                    "updated_epoch_ms"
                    ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);"
                ),
                (
                    record.job_id,
                    record.job_type,
                    payload_json,
                    record.status,
                    record.attempts,
                    record.max_attempts,
                    record.next_run_epoch_ms,
                    record.last_error,
                    record.result_summary,
                    record.created_epoch_ms,
                    record.updated_epoch_ms,
                ),
            )
            conn.commit()
        return record

    def get_job(self, job_id: str) -> BackgroundJobRecord:
        clean_id = job_id.strip()
        with self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT job_id, job_type, payload_json, status, attempts, max_attempts, "
                    "next_run_epoch_ms, last_error, result_summary, created_epoch_ms, "
                    "updated_epoch_ms FROM background_jobs WHERE job_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
        if row is None:
            raise InvalidInputError(f"Unknown job: {clean_id}", details={"job_id": clean_id})
        return self._row_to_record(tuple(row))

    def list_jobs(
        self,
        *,
        status: JobStatus | None = None,
        limit: int = 50,
    ) -> tuple[BackgroundJobRecord, ...]:
        clamped = max(1, min(limit, 500))
        with self.engine.connection() as conn:
            if status is not None:
                rows = conn.execute(
                    self.engine.adapt_sql(
                        "SELECT job_id, job_type, payload_json, status, attempts, max_attempts, "
                        "next_run_epoch_ms, last_error, result_summary, created_epoch_ms, "
                        "updated_epoch_ms FROM background_jobs WHERE status = ? "
                        "ORDER BY created_epoch_ms DESC, job_id DESC LIMIT ?;"
                    ),
                    (status, clamped),
                ).fetchall()
            else:
                rows = conn.execute(
                    self.engine.adapt_sql(
                        "SELECT job_id, job_type, payload_json, status, attempts, max_attempts, "
                        "next_run_epoch_ms, last_error, result_summary, created_epoch_ms, "
                        "updated_epoch_ms FROM background_jobs "
                        "ORDER BY created_epoch_ms DESC, job_id DESC LIMIT ?;"
                    ),
                    (clamped,),
                ).fetchall()
        return tuple(self._row_to_record(tuple(row)) for row in rows)

    def stats(self) -> JobQueueStats:
        counts: dict[str, int] = {
            "pending": 0,
            "running": 0,
            "completed": 0,
            "failed": 0,
            "dead_letter": 0,
        }
        with self.engine.connection() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) FROM background_jobs GROUP BY status;"
            ).fetchall()
        for row in rows:
            key = str(row[0])
            if key in counts:
                counts[key] = int(row[1])
        total = sum(counts.values())
        return JobQueueStats(
            pending=counts["pending"],
            running=counts["running"],
            completed=counts["completed"],
            failed=counts["failed"],
            dead_letter=counts["dead_letter"],
            total=total,
        )

    def retry_job(
        self,
        job_id: str,
        *,
        now_epoch_ms: int | None = None,
    ) -> BackgroundJobRecord:
        clean_id = job_id.strip()
        now_ms = int(time.time() * 1000) if now_epoch_ms is None else now_epoch_ms
        with self._lock, self.engine.connection() as conn:
            exists = conn.execute(
                self.engine.adapt_sql("SELECT job_id FROM background_jobs WHERE job_id = ?;"),
                (clean_id,),
            ).fetchone()
            if exists is None:
                raise InvalidInputError(f"Unknown job: {clean_id}", details={"job_id": clean_id})
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE background_jobs "
                    "SET status = 'pending', attempts = 0, next_run_epoch_ms = ?, "
                    "last_error = '', updated_epoch_ms = ? WHERE job_id = ?;"
                ),
                (now_ms, now_ms, clean_id),
            )
            conn.commit()
        return self.get_job(clean_id)

    def process_due_jobs(
        self,
        handler: Callable[[BackgroundJobRecord], str],
        *,
        now_epoch_ms: int | None = None,
        limit: int = 10,
    ) -> tuple[BackgroundJobRecord, ...]:
        now_ms = int(time.time() * 1000) if now_epoch_ms is None else now_epoch_ms
        clamped_limit = max(1, min(limit, 100))
        processed: list[BackgroundJobRecord] = []

        with self._lock:
            with self.engine.connection() as conn:
                due_rows = conn.execute(
                    self.engine.adapt_sql(
                        "SELECT job_id, job_type, payload_json, status, attempts, max_attempts, "
                        "next_run_epoch_ms, last_error, result_summary, created_epoch_ms, "
                        "updated_epoch_ms FROM background_jobs "
                        "WHERE status IN ('pending', 'failed') AND next_run_epoch_ms <= ? "
                        "ORDER BY next_run_epoch_ms ASC, created_epoch_ms ASC LIMIT ?;"
                    ),
                    (now_ms, clamped_limit),
                ).fetchall()

            due_jobs = [self._row_to_record(tuple(r)) for r in due_rows]
            for job in due_jobs:
                next_attempt = job.attempts + 1
                with self.engine.connection() as conn:
                    conn.execute(
                        self.engine.adapt_sql(
                            "UPDATE background_jobs "
                            "SET status = 'running', attempts = ?, updated_epoch_ms = ? "
                            "WHERE job_id = ?;"
                        ),
                        (next_attempt, now_ms, job.job_id),
                    )
                    conn.commit()
                running_job = job.model_copy(
                    update={
                        "status": "running",
                        "attempts": next_attempt,
                        "updated_epoch_ms": now_ms,
                    }
                )
                try:
                    summary = str(handler(running_job))
                    final_status: JobStatus = "completed"
                    final_error = ""
                    final_summary = summary
                    next_run = now_ms
                except Exception as exc:
                    final_summary = ""
                    final_error = str(exc)
                    if next_attempt >= running_job.max_attempts:
                        final_status = "dead_letter"
                        next_run = now_ms
                    else:
                        final_status = "failed"
                        backoff = self.base_backoff_ms * (2 ** (next_attempt - 1))
                        next_run = now_ms + backoff

                with self.engine.connection() as conn:
                    conn.execute(
                        self.engine.adapt_sql(
                            "UPDATE background_jobs "
                            "SET status = ?, last_error = ?, result_summary = ?, "
                            "next_run_epoch_ms = ?, updated_epoch_ms = ? WHERE job_id = ?;"
                        ),
                        (
                            final_status,
                            final_error,
                            final_summary,
                            next_run,
                            now_ms,
                            running_job.job_id,
                        ),
                    )
                    conn.commit()
                processed.append(
                    running_job.model_copy(
                        update={
                            "status": final_status,
                            "last_error": final_error,
                            "result_summary": final_summary,
                            "next_run_epoch_ms": next_run,
                        }
                    )
                )

        return tuple(processed)


__all__ = [
    "BackgroundJobRecord",
    "JobQueueManager",
    "JobQueueStats",
    "JobStatus",
]
