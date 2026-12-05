import json
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from plate_vision.data.profiles import get_country_profile
from plate_vision.utils.exceptions import ConfigurationError, DataIOError


class WatchlistCategory(StrEnum):
    ALLOWLIST = "allowlist"
    BLOCKLIST = "blocklist"
    VIP = "vip"
    STOLEN = "stolen"


class WatchlistEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2)
    country_code: str = Field(default="TR", min_length=2)
    category: WatchlistCategory
    note: str = Field(default="")


class WatchlistMatch(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    entry: WatchlistEntry
    matched_plate_text: str
    edit_distance: int = Field(ge=0)
    exact_match: bool


def _levenshtein_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)

    prev_row = list(range(len(b) + 1))
    for i, ch_a in enumerate(a, start=1):
        curr_row = [i]
        for j, ch_b in enumerate(b, start=1):
            cost = 0 if ch_a == ch_b else 1
            curr_row.append(
                min(
                    curr_row[j - 1] + 1,
                    prev_row[j] + 1,
                    prev_row[j - 1] + cost,
                )
            )
        prev_row = curr_row
    return prev_row[-1]


class WatchlistMatcher:
    def __init__(
        self,
        entries: Sequence[WatchlistEntry] = (),
        max_edit_distance: int = 0,
        *,
        storage_path: Path | None = None,
    ) -> None:
        if max_edit_distance < 0:
            raise ConfigurationError(
                "max_edit_distance must be >= 0",
                details={"max_edit_distance": max_edit_distance},
            )
        self.max_edit_distance = max_edit_distance
        self.storage_path = storage_path
        self._normalized_entries: list[tuple[str, str, WatchlistEntry]] = []
        source_entries = entries
        if not source_entries and storage_path is not None and storage_path.is_file():
            source_entries = self._load_entries_from_json(storage_path)
        for entry in source_entries:
            code = entry.country_code.strip().upper()
            profile = get_country_profile(code)
            normalized_plate = profile.normalize(entry.plate_text)
            self._normalized_entries.append((code, normalized_plate, entry))

    @staticmethod
    def _load_entries_from_json(path: Path) -> tuple[WatchlistEntry, ...]:
        try:
            raw_text = path.read_text(encoding="utf-8")
            parsed = json.loads(raw_text)
        except (OSError, json.JSONDecodeError) as exc:
            raise DataIOError(
                f"Failed to load watchlist entries from {path}",
                details={"path": str(path), "reason": str(exc)},
            ) from exc
        if not isinstance(parsed, list):
            raise DataIOError(
                f"Watchlist JSON at {path} must be a list",
                details={"path": str(path)},
            )
        try:
            return tuple(WatchlistEntry.model_validate(item) for item in parsed)
        except ValidationError as exc:
            raise DataIOError(
                f"Invalid watchlist entry in {path}",
                details={"path": str(path), "reason": str(exc)},
            ) from exc

    def save_json(self, path: Path | None = None) -> Path:
        target = path if path is not None else self.storage_path
        if target is None:
            raise ConfigurationError("storage_path must be set to save watchlist JSON")
        payload = [entry.model_dump(mode="json") for entry in self.list_entries()]
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except OSError as exc:
            raise DataIOError(
                f"Failed to save watchlist entries to {target}",
                details={"path": str(target), "reason": str(exc)},
            ) from exc
        return target

    @classmethod
    def from_json(
        cls,
        path: Path,
        *,
        max_edit_distance: int = 0,
        auto_persist: bool = True,
    ) -> Self:
        entries = cls._load_entries_from_json(path) if path.is_file() else ()
        return cls(
            entries=entries,
            max_edit_distance=max_edit_distance,
            storage_path=path if auto_persist else None,
        )

    def _upsert_entry(self, entry: WatchlistEntry) -> WatchlistEntry:
        code = entry.country_code.strip().upper()
        profile = get_country_profile(code)
        normalized_plate = profile.normalize(entry.plate_text)
        self._normalized_entries = [
            item
            for item in self._normalized_entries
            if not (
                item[0] == code
                and item[1] == normalized_plate
                and item[2].category == entry.category
            )
        ]
        self._normalized_entries.append((code, normalized_plate, entry))
        return entry

    def add_entry(self, entry: WatchlistEntry) -> WatchlistEntry:
        added = self._upsert_entry(entry)
        if self.storage_path is not None:
            self.save_json()
        return added

    def bulk_add_entries(self, entries: Sequence[WatchlistEntry]) -> tuple[WatchlistEntry, ...]:
        added = tuple(self._upsert_entry(entry) for entry in entries)
        if self.storage_path is not None:
            self.save_json()
        return added

    def list_entries(self) -> tuple[WatchlistEntry, ...]:
        return tuple(item[2] for item in self._normalized_entries)

    def remove_entry(
        self,
        plate_text: str,
        country_code: str = "TR",
    ) -> bool:
        target_code = country_code.strip().upper()
        profile = get_country_profile(target_code)
        query_norm = profile.normalize(plate_text)
        before = len(self._normalized_entries)
        self._normalized_entries = [
            item
            for item in self._normalized_entries
            if not (item[0] == target_code and item[1] == query_norm)
        ]
        removed = len(self._normalized_entries) < before
        if removed and self.storage_path is not None:
            self.save_json()
        return removed

    def check(
        self,
        plate_text: str,
        country_code: str = "TR",
    ) -> tuple[WatchlistMatch, ...]:
        target_code = country_code.strip().upper()
        profile = get_country_profile(target_code)
        query_norm = profile.normalize(plate_text)
        matches: list[WatchlistMatch] = []

        for entry_code, entry_norm, entry in self._normalized_entries:
            if entry_code != target_code:
                continue
            dist = _levenshtein_distance(query_norm, entry_norm)
            if dist <= self.max_edit_distance:
                matches.append(
                    WatchlistMatch(
                        entry=entry,
                        matched_plate_text=entry_norm,
                        edit_distance=dist,
                        exact_match=(dist == 0),
                    )
                )

        matches.sort(key=lambda item: (item.edit_distance, item.entry.plate_text))
        return tuple(matches)


__all__ = [
    "WatchlistCategory",
    "WatchlistEntry",
    "WatchlistMatch",
    "WatchlistMatcher",
]
