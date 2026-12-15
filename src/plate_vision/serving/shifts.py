import sqlite3
import threading
import time
from contextlib import closing
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import DataIOError, InvalidInputError
from plate_vision.video.parking import ParkingLotManager


class OperatorShiftRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    shift_id: str = Field(min_length=1)
    operator_username: str = Field(min_length=1)
    opened_at_ms: int = Field(ge=0)
    closed_at_ms: int | None = None
    opening_cash: float = Field(default=0.0, ge=0.0)
    collected_revenue: float = Field(default=0.0, ge=0.0)
    expected_drawer_total: float = Field(default=0.0, ge=0.0)
    entries_count: int = Field(default=0, ge=0)
    exits_count: int = Field(default=0, ge=0)
    vip_free_exits: int = Field(default=0, ge=0)
    paid_exits: int = Field(default=0, ge=0)
    currency: str = Field(default="TRY", min_length=3, max_length=3)
    note: str = ""
    is_open: bool = True


class ShiftZReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    shift: OperatorShiftRecord
    generated_at_ms: int = Field(ge=0)
    summary_lines: tuple[str, ...]


class ShiftManager:
    """Thread-safe operator shift and Z-report ledger backed by optional SQLite."""

    def __init__(self, *, db_path: Path | None = None) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._shifts: dict[str, OperatorShiftRecord] = {}
        self._order: list[str] = []
        self._next_seq = 1
        if self.db_path is not None:
            self._init_and_load_db(self.db_path)

    def _init_and_load_db(self, db_path: Path) -> None:
        try:
            db_path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(db_path)) as conn:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS operator_shifts ("
                    "shift_id TEXT PRIMARY KEY, "
                    "opened_at_ms INTEGER NOT NULL, "
                    "payload_json TEXT NOT NULL"
                    ");"
                )
                for row in conn.execute(
                    "SELECT payload_json FROM operator_shifts ORDER BY opened_at_ms ASC;"
                ).fetchall():
                    rec = OperatorShiftRecord.model_validate_json(str(row[0]))
                    self._shifts[rec.shift_id] = rec
                    self._order.append(rec.shift_id)
                self._next_seq = len(self._order) + 1
                conn.commit()
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise DataIOError(
                f"Failed to initialize shifts SQLite store at {db_path}",
                details={"path": str(db_path), "reason": str(exc)},
            ) from exc

    def _persist_shift(self, rec: OperatorShiftRecord) -> None:
        if self.db_path is None:
            return
        try:
            with closing(sqlite3.connect(self.db_path)) as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO operator_shifts "
                    "(shift_id, opened_at_ms, payload_json) VALUES (?, ?, ?);",
                    (rec.shift_id, rec.opened_at_ms, rec.model_dump_json()),
                )
                conn.commit()
        except sqlite3.Error as exc:
            raise DataIOError(
                f"Failed to persist shift to {self.db_path}",
                details={"path": str(self.db_path), "reason": str(exc)},
            ) from exc

    def open_shift(
        self,
        operator_username: str,
        *,
        opening_cash: float = 0.0,
        note: str = "",
        timestamp_ms: int | None = None,
    ) -> OperatorShiftRecord:
        clean_user = operator_username.strip() or "operator"
        if opening_cash < 0.0:
            raise InvalidInputError(
                "opening_cash must be >= 0.0",
                details={"opening_cash": opening_cash},
            )
        ts_ms = timestamp_ms if timestamp_ms is not None else int(time.time() * 1000)
        with self._lock:
            for existing in self._shifts.values():
                if existing.is_open and existing.operator_username == clean_user:
                    raise InvalidInputError(
                        "An open shift already exists for this operator",
                        details={
                            "operator_username": clean_user,
                            "shift_id": existing.shift_id,
                        },
                    )
            shift_id = f"shift_{self._next_seq:05d}"
            self._next_seq += 1
            rec = OperatorShiftRecord(
                shift_id=shift_id,
                operator_username=clean_user,
                opened_at_ms=ts_ms,
                opening_cash=round(opening_cash, 2),
                expected_drawer_total=round(opening_cash, 2),
                note=note.strip(),
                is_open=True,
            )
            self._shifts[shift_id] = rec
            self._order.append(shift_id)
            self._persist_shift(rec)
            return rec

    def close_shift(
        self,
        shift_id: str,
        *,
        parking: ParkingLotManager,
        closing_note: str = "",
        timestamp_ms: int | None = None,
    ) -> ShiftZReport:
        clean_id = shift_id.strip()
        ts_ms = timestamp_ms if timestamp_ms is not None else int(time.time() * 1000)
        with self._lock:
            rec = self._shifts.get(clean_id)
            if rec is None:
                raise InvalidInputError(
                    f"Unknown shift_id: {clean_id}",
                    details={"shift_id": clean_id},
                )
            if not rec.is_open:
                raise InvalidInputError(
                    f"Shift {clean_id} is already closed",
                    details={"shift_id": clean_id},
                )
            if ts_ms < rec.opened_at_ms:
                raise InvalidInputError(
                    "Shift close timestamp cannot precede open timestamp",
                    details={"opened_at_ms": rec.opened_at_ms, "closed_at_ms": ts_ms},
                )

            all_sessions = (*parking.active_sessions(), *parking.closed_sessions())
            entries_count = sum(
                1 for s in all_sessions if rec.opened_at_ms <= s.entry_timestamp_ms <= ts_ms
            )
            closed_in_window = [
                s
                for s in parking.closed_sessions()
                if s.exit_timestamp_ms is not None
                and rec.opened_at_ms <= s.exit_timestamp_ms <= ts_ms
            ]
            exits_count = len(closed_in_window)
            vip_free_exits = sum(1 for s in closed_in_window if s.is_vip and s.fee_amount == 0.0)
            paid_exits = sum(1 for s in closed_in_window if s.fee_amount > 0.0)
            collected = round(sum(s.fee_amount for s in closed_in_window), 2)
            drawer_total = round(rec.opening_cash + collected, 2)
            merged_note = closing_note.strip() or rec.note

            updated = OperatorShiftRecord(
                shift_id=rec.shift_id,
                operator_username=rec.operator_username,
                opened_at_ms=rec.opened_at_ms,
                closed_at_ms=ts_ms,
                opening_cash=rec.opening_cash,
                collected_revenue=collected,
                expected_drawer_total=drawer_total,
                entries_count=entries_count,
                exits_count=exits_count,
                vip_free_exits=vip_free_exits,
                paid_exits=paid_exits,
                currency=parking.tariff.currency,
                note=merged_note,
                is_open=False,
            )
            self._shifts[clean_id] = updated
            self._persist_shift(updated)

        summary_lines = (
            f"Shift: {updated.shift_id} ({updated.operator_username})",
            f"Entries: {updated.entries_count} | Exits: {updated.exits_count}",
            f"Paid Exits: {updated.paid_exits} | Free VIP: {updated.vip_free_exits}",
            f"Opening Cash: {updated.opening_cash:.2f} {updated.currency}",
            f"Collected Revenue: {updated.collected_revenue:.2f} {updated.currency}",
            f"Expected Drawer Total: {updated.expected_drawer_total:.2f} {updated.currency}",
        )
        return ShiftZReport(
            shift=updated,
            generated_at_ms=ts_ms,
            summary_lines=summary_lines,
        )

    def list_shifts(self, *, limit: int = 30) -> tuple[OperatorShiftRecord, ...]:
        capped = max(1, limit)
        with self._lock:
            ordered = [self._shifts[sid] for sid in self._order if sid in self._shifts]
            return tuple(reversed(ordered[-capped:]))


__all__ = [
    "OperatorShiftRecord",
    "ShiftManager",
    "ShiftZReport",
]
