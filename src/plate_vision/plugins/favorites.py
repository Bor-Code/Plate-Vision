import sqlite3
import threading
import time
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError


class FavoritePlateShortcut(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str
    country_code: str
    label: str
    default_zone: str
    created_epoch_ms: int = Field(ge=0)


class FavoritePlatesStore:
    """Thread-safe SQLite store for operator quick-access favorite plates."""

    def __init__(self, db_path: str | Path | None = None, *, max_items: int = 100) -> None:
        self._lock = threading.RLock()
        self._db_path: Path | None = Path(db_path) if db_path is not None else None
        self._max_items = max(10, int(max_items))
        self._items: dict[str, FavoritePlateShortcut] = {}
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
                CREATE TABLE IF NOT EXISTS favorite_plates (
                    plate_text TEXT PRIMARY KEY,
                    country_code TEXT NOT NULL,
                    label TEXT NOT NULL,
                    default_zone TEXT NOT NULL,
                    created_epoch_ms INTEGER NOT NULL
                )
                """
            )
            rows = conn.execute(
                """
                SELECT plate_text, country_code, label, default_zone, created_epoch_ms
                FROM favorite_plates
                ORDER BY created_epoch_ms ASC
                """
            ).fetchall()
            conn.commit()
        for plate_text, country_code, label, default_zone, created_ms in rows:
            rec = FavoritePlateShortcut(
                plate_text=str(plate_text),
                country_code=str(country_code),
                label=str(label),
                default_zone=str(default_zone),
                created_epoch_ms=max(0, int(created_ms)),
            )
            self._items[rec.plate_text] = rec

    def _persist(self, item: FavoritePlateShortcut) -> None:
        if self._db_path is None:
            return
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO favorite_plates (
                    plate_text, country_code, label, default_zone, created_epoch_ms
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(plate_text) DO UPDATE SET
                    country_code = excluded.country_code,
                    label = excluded.label,
                    default_zone = excluded.default_zone
                """,
                (
                    item.plate_text,
                    item.country_code,
                    item.label,
                    item.default_zone,
                    item.created_epoch_ms,
                ),
            )
            conn.commit()

    def upsert_favorite(
        self,
        plate_text: str,
        *,
        country_code: str = "TR",
        label: str = "",
        default_zone: str = "MAIN",
    ) -> FavoritePlateShortcut:
        clean_plate = plate_text.strip().upper()
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must contain at least 2 characters.")
        rec = FavoritePlateShortcut(
            plate_text=clean_plate,
            country_code=country_code.strip().upper() or "TR",
            label=label.strip() or clean_plate,
            default_zone=default_zone.strip().upper() or "MAIN",
            created_epoch_ms=int(time.time() * 1000),
        )
        with self._lock:
            self._items[clean_plate] = rec
            if len(self._items) > self._max_items:
                oldest = next(iter(self._items))
                self._items.pop(oldest, None)
            self._persist(rec)
            return rec

    def list_favorites(self) -> tuple[FavoritePlateShortcut, ...]:
        with self._lock:
            return tuple(reversed(list(self._items.values())))

    def remove_favorite(self, plate_text: str) -> bool:
        clean = plate_text.strip().upper()
        with self._lock:
            removed = self._items.pop(clean, None) is not None
            if removed and self._db_path is not None:
                with self._connect() as conn:
                    conn.execute("DELETE FROM favorite_plates WHERE plate_text = ?", (clean,))
                    conn.commit()
            return removed


__all__ = [
    "FavoritePlateShortcut",
    "FavoritePlatesStore",
]
