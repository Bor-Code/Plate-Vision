from plate_vision.pipeline.watchlist import (
    WatchlistCategory,
    WatchlistEntry,
    WatchlistMatcher,
)


def test_watchlist_matcher_add_list_and_remove_entries() -> None:
    matcher = WatchlistMatcher()
    assert matcher.list_entries() == ()

    e1 = WatchlistEntry(
        plate_text="34 abc 123",
        country_code="TR",
        category=WatchlistCategory.STOLEN,
        note="Stolen sedan",
    )
    e2 = WatchlistEntry(
        plate_text="34ABC123",
        country_code="tr",
        category=WatchlistCategory.STOLEN,
        note="Updated stolen note",
    )
    e3 = WatchlistEntry(
        plate_text="06VIP99",
        country_code="TR",
        category=WatchlistCategory.VIP,
    )

    matcher.add_entry(e1)
    matcher.add_entry(e2)
    matcher.add_entry(e3)

    listed = matcher.list_entries()
    assert len(listed) == 2
    assert listed[0].note == "Updated stolen note"
    assert listed[1].plate_text == "06VIP99"

    matches = matcher.check("34-ABC-123", country_code="TR")
    assert len(matches) == 1
    assert matches[0].entry.category is WatchlistCategory.STOLEN

    assert matcher.remove_entry("34ABC123", country_code="TR") is True
    assert matcher.remove_entry("34ABC123", country_code="TR") is False
    assert len(matcher.list_entries()) == 1
