from pathlib import Path

from plate_vision.utils.storage import (
    InMemoryPredictionStore,
    LocalJsonlPredictionStore,
    PredictionAuditRecord,
    SqlitePredictionStore,
    build_audit_record,
    search_audit_records,
    summarize_audit_records,
)


def _sample_records() -> list[PredictionAuditRecord]:
    return [
        build_audit_record(
            b"frame-1",
            country_code="TR",
            plate_texts=("34ABC123",),
            confidences=(0.95,),
            latency_ms=10.0,
            cached=False,
        ),
        build_audit_record(
            b"frame-2",
            country_code="DE",
            plate_texts=("BXY998", "34XYZ01"),
            confidences=(0.91, 0.88),
            latency_ms=20.0,
            cached=True,
        ),
        build_audit_record(
            b"frame-3",
            country_code="TR",
            plate_texts=("06abc789",),
            confidences=(0.92,),
            latency_ms=30.0,
            cached=False,
        ),
    ]


def test_search_audit_records_filters_case_country_and_limit() -> None:
    records = _sample_records()

    abc_matches = search_audit_records(records, "abc")
    assert len(abc_matches) == 2
    assert abc_matches[0].plate_texts == ("34ABC123",)
    assert abc_matches[1].plate_texts == ("06abc789",)

    tr_limited = search_audit_records(records, "abc", country_code="tr", limit=1)
    assert len(tr_limited) == 1
    assert tr_limited[0].plate_texts == ("06abc789",)

    de_matches = search_audit_records(records, "", country_code="DE")
    assert len(de_matches) == 1
    assert de_matches[0].country_code == "DE"

    assert search_audit_records(records, "ABC", limit=0) == ()


def test_summarize_audit_records_empty_and_populated() -> None:
    empty_summary = summarize_audit_records(())
    assert empty_summary.total_records == 0
    assert empty_summary.unique_plates == 0
    assert empty_summary.cache_hit_rate == 0.0
    assert empty_summary.mean_latency_ms == 0.0
    assert empty_summary.country_counts == {}

    records = _sample_records()
    summary = summarize_audit_records(records)
    assert summary.total_records == 3
    assert summary.unique_plates == 4
    assert summary.total_plates_detected == 4
    assert summary.cached_records == 1
    assert summary.cache_hit_rate == 0.3333
    assert summary.mean_latency_ms == 20.0
    assert summary.country_counts == {"DE": 1, "TR": 2}


def test_prediction_stores_search_and_summarize_consistently(tmp_path: Path) -> None:
    records = _sample_records()
    mem_store = InMemoryPredictionStore()
    jsonl_store = LocalJsonlPredictionStore(tmp_path / "audit.jsonl")
    sqlite_store = SqlitePredictionStore(tmp_path / "audit.db")

    for rec in records:
        mem_store.save(rec)
        jsonl_store.save(rec)
        sqlite_store.save(rec)

    for store in (mem_store, jsonl_store, sqlite_store):
        found = store.search_by_plate("34", country_code="TR")
        assert len(found) == 1
        assert found[0].plate_texts == ("34ABC123",)
        summary = store.summarize()
        assert summary.total_records == 3
        assert summary.unique_plates == 4
        assert summary.country_counts == {"DE": 1, "TR": 2}
        assert store.search_by_plate("34", limit=0) == ()
