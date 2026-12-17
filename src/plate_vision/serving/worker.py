from __future__ import annotations

import asyncio
import contextlib
import threading
import time
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from plate_vision.db import JobQueueManager

if TYPE_CHECKING:
    from plate_vision.serving.state import ServingState


class WorkerStatusSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    running: bool
    enabled: bool
    poll_interval_seconds: float = Field(gt=0.0)
    batch_limit: int = Field(ge=1)
    cycles_completed: int = Field(ge=0)
    jobs_processed_total: int = Field(ge=0)
    last_cycle_epoch_ms: int | None = None
    last_error: str = ""


class BackgroundWorkerService:
    """Continuous asyncio worker loop draining persistent DB background_jobs."""

    def __init__(
        self,
        state: ServingState,
        *,
        enabled: bool = True,
        poll_interval_seconds: float = 5.0,
        batch_limit: int = 10,
    ) -> None:
        if poll_interval_seconds <= 0.0:
            msg = "poll_interval_seconds must be > 0.0"
            raise ValueError(msg)
        if batch_limit < 1:
            msg = "batch_limit must be >= 1"
            raise ValueError(msg)
        self.state = state
        self.enabled = enabled
        self.poll_interval_seconds = poll_interval_seconds
        self.batch_limit = batch_limit
        self._lock = threading.Lock()
        self._stop_event: asyncio.Event | None = None
        self._task: asyncio.Task[None] | None = None
        self._cycles_completed = 0
        self._jobs_processed_total = 0
        self._last_cycle_epoch_ms: int | None = None
        self._last_error = ""

    async def start(self) -> None:
        if not self.enabled:
            return
        if self._task is not None and not self._task.done():
            return
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        self._stop_event = None

    async def _run_loop(self) -> None:
        while self._stop_event is not None and not self._stop_event.is_set():
            if self.enabled:
                await self.run_once()
            if self._stop_event is None or self._stop_event.is_set():
                break
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self.poll_interval_seconds,
                )

    def _run_sync_batch(self) -> int:
        queue = self.state.job_queue or JobQueueManager(self.state.db_engine)
        processed = queue.process_due_jobs(
            self.state.execute_background_job,
            limit=self.batch_limit,
        )
        return len(processed)

    async def run_once(self) -> WorkerStatusSnapshot:
        try:
            count = await run_in_threadpool(self._run_sync_batch)
            with self._lock:
                self._cycles_completed += 1
                self._jobs_processed_total += count
                self._last_cycle_epoch_ms = int(time.time() * 1000)
                self._last_error = ""
        except Exception as exc:
            with self._lock:
                self._cycles_completed += 1
                self._last_cycle_epoch_ms = int(time.time() * 1000)
                self._last_error = str(exc)
        return self.status()

    async def set_enabled(self, enabled: bool) -> WorkerStatusSnapshot:
        self.enabled = enabled
        if enabled and (self._task is None or self._task.done()):
            await self.start()
        elif not enabled and self._task is not None:
            await self.stop()
        return self.status()

    def status(self) -> WorkerStatusSnapshot:
        running = bool(self._task is not None and not self._task.done())
        with self._lock:
            return WorkerStatusSnapshot(
                running=running,
                enabled=self.enabled,
                poll_interval_seconds=self.poll_interval_seconds,
                batch_limit=self.batch_limit,
                cycles_completed=self._cycles_completed,
                jobs_processed_total=self._jobs_processed_total,
                last_cycle_epoch_ms=self._last_cycle_epoch_ms,
                last_error=self._last_error,
            )


__all__ = [
    "BackgroundWorkerService",
    "WorkerStatusSnapshot",
]
