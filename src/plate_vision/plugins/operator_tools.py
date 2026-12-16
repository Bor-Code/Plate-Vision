import math
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.data.profiles import DEFAULT_PROFILE_REGISTRY
from plate_vision.pipeline.postprocess import MultiCountryPostProcessor, postprocess_plate_text
from plate_vision.pipeline.watchlist import WatchlistMatcher
from plate_vision.utils.exceptions import InvalidInputError
from plate_vision.video.parking import ParkingLotManager

NotePriority = Literal["normal", "urgent"]


class OperatorNote(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    note_id: str
    author: str
    plate_text: str
    priority: NotePriority
    content: str
    created_epoch_ms: int = Field(ge=0)


class OperatorPluginInfo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plugin_id: str
    name: str
    category: str
    description: str
    input_hint: str


class OperatorPluginRunResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plugin_id: str
    ok: bool
    headline: str
    summary: str
    badge: str
    details: dict[str, Any]


_OPERATOR_PLUGINS: tuple[OperatorPluginInfo, ...] = (
    OperatorPluginInfo(
        plugin_id="quick_gate_assistant",
        name="Quick Gate Decision Assistant",
        category="gate",
        description="Checks watchlist, active parking, VIP pass, and visitor status for a plate.",
        input_hint="Enter plate (e.g. 34ABC123)",
    ),
    OperatorPluginInfo(
        plugin_id="plate_ocr_fixer",
        name="Plate OCR Fixer & Country Guesser",
        category="ocr",
        description="Cleans noisy OCR characters and detects the closest matching country format.",
        input_hint="Enter noisy OCR text (e.g. 34 0BC 123)",
    ),
    OperatorPluginInfo(
        plugin_id="fee_estimator",
        name="Instant Fee & Discount Calculator",
        category="tariff",
        description=(
            "Estimates parking fee using active tariff, VIP subscription, and visitor pass."
        ),
        input_hint="Enter duration minutes and optional plate",
    ),
)


class OperatorNoteStore:
    """Thread-safe SQLite store for shift handover and gate operator notes."""

    def __init__(self, db_path: str | Path | None = None, *, max_notes: int = 200) -> None:
        self._lock = threading.RLock()
        self._db_path: Path | None = Path(db_path) if db_path is not None else None
        self._max_notes = max(20, int(max_notes))
        self._notes: list[OperatorNote] = []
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
                CREATE TABLE IF NOT EXISTS operator_notes (
                    note_id TEXT PRIMARY KEY,
                    author TEXT NOT NULL,
                    plate_text TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_epoch_ms INTEGER NOT NULL
                )
                """
            )
            rows = conn.execute(
                """
                SELECT note_id, author, plate_text, priority, content, created_epoch_ms
                FROM operator_notes
                ORDER BY created_epoch_ms ASC
                """
            ).fetchall()
            conn.commit()
        loaded: list[OperatorNote] = []
        for note_id, author, plate_text, priority, content, created_ms in rows:
            prio: NotePriority = "urgent" if str(priority) == "urgent" else "normal"
            loaded.append(
                OperatorNote(
                    note_id=str(note_id),
                    author=str(author),
                    plate_text=str(plate_text),
                    priority=prio,
                    content=str(content),
                    created_epoch_ms=max(0, int(created_ms)),
                )
            )
        self._notes = loaded[-self._max_notes :]

    def add_note(
        self,
        *,
        author: str,
        content: str,
        plate_text: str = "",
        priority: NotePriority = "normal",
    ) -> OperatorNote:
        clean_content = content.strip()
        if not clean_content:
            raise InvalidInputError("Note content must not be empty.")
        clean_plate = plate_text.strip().upper()
        clean_author = author.strip() or "operator"
        note = OperatorNote(
            note_id=uuid.uuid4().hex[:12],
            author=clean_author,
            plate_text=clean_plate,
            priority=priority,
            content=clean_content,
            created_epoch_ms=int(time.time() * 1000),
        )
        with self._lock:
            self._notes.append(note)
            if len(self._notes) > self._max_notes:
                self._notes = self._notes[-self._max_notes :]
            if self._db_path is not None:
                with self._connect() as conn:
                    conn.execute(
                        """
                        INSERT INTO operator_notes
                        (note_id, author, plate_text, priority, content, created_epoch_ms)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            note.note_id,
                            note.author,
                            note.plate_text,
                            note.priority,
                            note.content,
                            note.created_epoch_ms,
                        ),
                    )
                    conn.commit()
        return note

    def list_notes(self, *, limit: int = 30) -> tuple[OperatorNote, ...]:
        bounded = max(1, int(limit))
        with self._lock:
            return tuple(reversed(self._notes[-bounded:]))

    def remove_note(self, note_id: str) -> bool:
        clean_id = note_id.strip()
        with self._lock:
            before = len(self._notes)
            self._notes = [item for item in self._notes if item.note_id != clean_id]
            removed = len(self._notes) < before
            if removed and self._db_path is not None:
                with self._connect() as conn:
                    conn.execute(
                        "DELETE FROM operator_notes WHERE note_id = ?",
                        (clean_id,),
                    )
                    conn.commit()
            return removed


def list_operator_plugins() -> tuple[OperatorPluginInfo, ...]:
    return _OPERATOR_PLUGINS


def run_operator_plugin(
    plugin_id: str,
    *,
    parking: ParkingLotManager,
    watchlist: WatchlistMatcher,
    plate_text: str = "",
    country_code: str = "TR",
    duration_minutes: float = 60.0,
) -> OperatorPluginRunResult:
    clean_id = plugin_id.strip()
    clean_plate = plate_text.strip().upper()
    clean_country = country_code.strip().upper() or "TR"
    now_ms = int(time.time() * 1000)

    if clean_id == "quick_gate_assistant":
        if len(clean_plate) < 2:
            raise InvalidInputError(
                "quick_gate_assistant requires plate_text with at least 2 characters.",
                details={"plugin_id": clean_id},
            )
        checked = postprocess_plate_text(clean_plate, country_code=clean_country)
        norm_plate = checked.corrected_text
        wl_matches = watchlist.check(norm_plate, country_code=checked.country_code)
        is_vip_sub = parking.has_active_subscription(
            norm_plate,
            country_code=checked.country_code,
            timestamp_ms=now_ms,
        )
        vpass = parking.active_visitor_pass(
            norm_plate,
            country_code=checked.country_code,
            at_epoch_ms=now_ms,
        )
        active = any(
            s.plate_text == norm_plate and s.country_code == checked.country_code
            for s in parking.active_sessions()
        )
        if wl_matches:
            cats = [m.entry.category.value for m in wl_matches]
            verdict = "WATCHLIST_MATCH"
            summary = f"Alert ({', '.join(cats)}) - active_inside={active}"
            badge = "ALARM"
        elif is_vip_sub:
            verdict = "VIP_SUBSCRIPTION"
            summary = "Active VIP subscription - eligible for barrier open."
            badge = "VIP"
        elif vpass is not None:
            verdict = "VISITOR_PASS"
            summary = f"Visitor pass active ({vpass.free_minutes:.0f} min free)."
            badge = "VISITOR"
        elif active:
            verdict = "ACTIVE_INSIDE"
            summary = "Vehicle is currently parked inside; ready for exit."
            badge = "INSIDE"
        else:
            verdict = "STANDARD_ENTRY"
            summary = "No alert or block; ready for standard gate entry."
            badge = "READY"
        return OperatorPluginRunResult(
            plugin_id=clean_id,
            ok=True,
            headline=f"{norm_plate} ({checked.country_code}) - {verdict}",
            summary=summary,
            badge=badge,
            details={
                "normalized_plate": norm_plate,
                "country_code": checked.country_code,
                "is_valid_format": checked.is_valid_format,
                "watchlist_hits": [m.entry.category.value for m in wl_matches],
                "has_vip_subscription": is_vip_sub,
                "has_visitor_pass": vpass is not None,
                "currently_inside": active,
            },
        )

    if clean_id == "plate_ocr_fixer":
        if len(clean_plate) < 2:
            raise InvalidInputError(
                "plate_ocr_fixer requires plate_text with at least 2 characters.",
                details={"plugin_id": clean_id},
            )
        processor = MultiCountryPostProcessor(
            country_codes=DEFAULT_PROFILE_REGISTRY.available_codes()
        )
        resolved = processor.resolve(clean_plate)
        badge = "VALID" if resolved.is_valid_format else "CHECK"
        return OperatorPluginRunResult(
            plugin_id=clean_id,
            ok=True,
            headline=f"{resolved.corrected_text} ({resolved.country_code})",
            summary=(
                f"raw={resolved.raw_text} | normalized={resolved.normalized_text} "
                f"| corrected={resolved.was_corrected}"
            ),
            badge=badge,
            details={
                "raw_text": resolved.raw_text,
                "normalized_text": resolved.normalized_text,
                "corrected_text": resolved.corrected_text,
                "country_code": resolved.country_code,
                "is_valid_format": resolved.is_valid_format,
                "was_corrected": resolved.was_corrected,
            },
        )

    if clean_id == "fee_estimator":
        minutes = max(0.0, float(duration_minutes))
        tariff = parking.tariff
        is_vip = False
        visitor_free: float | None = None
        if len(clean_plate) >= 2:
            is_vip = parking.has_active_subscription(
                clean_plate,
                country_code=clean_country,
                timestamp_ms=now_ms,
            )
            vpass = parking.active_visitor_pass(
                clean_plate,
                country_code=clean_country,
                at_epoch_ms=now_ms,
            )
            if vpass is not None:
                visitor_free = vpass.free_minutes
        if is_vip and tariff.vip_free_parking:
            fee = 0.0
            reason = "VIP free parking"
        else:
            effective_grace = (
                max(tariff.grace_period_minutes, visitor_free)
                if visitor_free is not None
                else tariff.grace_period_minutes
            )
            if minutes <= effective_grace:
                fee = 0.0
                reason = f"Within grace period ({effective_grace:.0f} min)"
            else:
                billable_mins = (minutes - effective_grace) if visitor_free is not None else minutes
                hours = math.ceil(billable_mins / 60.0)
                days = max(1, math.ceil(minutes / 1440.0))
                fee = round(min(hours * tariff.hourly_rate, days * tariff.daily_max_rate), 2)
                reason = f"Tariff {tariff.hourly_rate:.2f} TRY/hr (cap {tariff.daily_max_rate:.2f})"
        return OperatorPluginRunResult(
            plugin_id=clean_id,
            ok=True,
            headline=f"Estimated Fee: {fee:.2f} TRY ({minutes:.0f} min)",
            summary=reason,
            badge="FREE" if fee == 0.0 else f"{fee:.0f} TRY",
            details={
                "plate_text": clean_plate or None,
                "duration_minutes": minutes,
                "estimated_fee": fee,
                "currency": "TRY",
                "is_vip_subscription": is_vip,
                "visitor_free_minutes": visitor_free,
            },
        )

    raise InvalidInputError(
        f"Unknown operator plugin_id: {clean_id}",
        details={"plugin_id": clean_id},
    )


__all__ = [
    "NotePriority",
    "OperatorNote",
    "OperatorNoteStore",
    "OperatorPluginInfo",
    "OperatorPluginRunResult",
    "list_operator_plugins",
    "run_operator_plugin",
]
