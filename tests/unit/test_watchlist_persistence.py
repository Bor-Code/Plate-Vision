from pathlib import Path

import pytest

from plate_vision.pipeline.watchlist import (
    WatchlistCategory,
    WatchlistEntry,
    WatchlistMatcher,
)
from plate_vision.utils.exceptions import ConfigurationError, DataIOError


def test_watchlist_persistence_save_load_bulk_and_remove(tmp_path: Path) -> None:
    store_path = tmp_path / "watchlist.json"

    matcher = WatchlistMatcher.from_json(store_path, max_edit_distance=1)
    assert matcher.list_entries() == ()

    entry_a = WatchlistEntry(
        plate_text="34ABC123",
        country_code="TR",
        category=WatchlistCategory.STOLEN,
        note="Case 1",
    )
    matcher.add_entry(entry_a)
    assert store_path.is_file()

    bulk_entries = [
        WatchlistEntry(
            plate_text="06VIP999",
            country_code="TR",
            category=WatchlistCategory.VIP,
            note="Diplomatic",
        ),
        WatchlistEntry(
            plate_text="BXY123",
            country_code="DE",
            category=WatchlistCategory.BLOCKLIST,
            note="Blocked",
        ),
    ]
    added = matcher.bulk_add_entries(bulk_entries)
    assert len(added) == 2

    reloaded = WatchlistMatcher(storage_path=store_path, max_edit_distance=1)
    assert len(reloaded.list_entries()) == 3
    assert len(reloaded.check("34ABC123", country_code="TR")) == 1
    assert len(reloaded.check("06VIP999", country_code="TR")) == 1

    assert reloaded.remove_entry("BXY123", country_code="DE") is True
    assert reloaded.remove_entry("ZZZ000", country_code="DE") is False

    reloaded_again = WatchlistMatcher.from_json(store_path, auto_persist=False)
    assert len(reloaded_again.list_entries()) == 2
    assert reloaded_again.storage_path is None


def test_watchlist_persistence_error_handling(tmp_path: Path) -> None:
    no_path_matcher = WatchlistMatcher()
    with pytest.raises(ConfigurationError):
        no_path_matcher.save_json()

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(DataIOError):
        WatchlistMatcher.from_json(bad_json)

    not_list = tmp_path / "dict.json"
    not_list.write_text('{"plate_text": "34ABC123"}', encoding="utf-8")
    with pytest.raises(DataIOError):
        WatchlistMatcher.from_json(not_list)

    bad_entry = tmp_path / "bad_entry.json"
    bad_entry.write_text('[{"plate_text": "34ABC123"}]', encoding="utf-8")
    with pytest.raises(DataIOError):
        WatchlistMatcher.from_json(bad_entry)
