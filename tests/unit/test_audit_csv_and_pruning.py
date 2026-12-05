from pathlib import Path

import pytest

from plate_vision.utils import (
    InMemoryPredictionStore,
    InvalidInputError,
    LocalJsonlPredictionStore,
    PredictionAuditRecord,
    SqlitePredictionStore,
    format_audit_records_csv,
)


def _make_record(
    seed: str,
    *,
    country_code: str,
    plates: tuple[str, ...],
    confidences: tuple[float, ...],
    timestamp_epoch_ms: int,
    cached: bool = False,
) -> PredictionAuditRecord:
    return PredictionAuditRecord(
        payload_sha256=seed * 64,
        country_code=country_code,
        plate_texts=plates,
        confidences=confidences,
        latency_ms=12.5,
        cached=cached,
        timestamp_epoch_ms=timestamp_epoch_ms,
    )


def test_format_audit_records_csv_empty_and_populated() -> None:
    empty_csv = format_audit_records_csv(())
    assert empty_csv == (
        "timestamp_epoch_ms,country_code,plate_texts,confidences,latency_ms,cached,payload_sha256\n"
    )

    records = (
        _make_record(
            "a",
            country_code="TR",
            plates=("34SVS06", "06ANK001"),
            confidences=(0.95123, 0.88),
            timestamp_epoch_ms=1000,
            cached=False,
        ),
        _make_record(
            "b",
            country_code="DE",
            plates=("BABC123",),
            confidences=(0.99,),
            timestamp_epoch_ms=2000,
            cached=True,
        ),
    )
    csv_text = format_audit_records_csv(records)
    lines = csv_text.strip().splitlines()
    assert len(lines) == 3
    assert lines[1] == "1000,TR,34SVS06;06ANK001,0.9512;0.8800,12.5000,false," + ("a" * 64)
    assert lines[2] == "2000,DE,BABC123,0.9900,12.5000,true," + ("b" * 64)


def test_prune_older_than_across_all_stores(tmp_path: Path) -> None:
    r1 = _make_record(
        "1",
        country_code="TR",
        plates=("34AAA01",),
        confidences=(0.9,),
        timestamp_epoch_ms=100,
    )
    r2 = _make_record(
        "2",
        country_code="TR",
        plates=("34BBB02",),
        confidences=(0.91,),
        timestamp_epoch_ms=500,
    )
    r3 = _make_record(
        "3",
        country_code="DE",
        plates=("MAB123",),
        confidences=(0.92,),
        timestamp_epoch_ms=900,
    )

    mem_store = InMemoryPredictionStore()
    for rec in (r1, r2, r3):
        mem_store.save(rec)
    assert mem_store.prune_older_than(500) == 1
    assert [r.timestamp_epoch_ms for r in mem_store.list_records()] == [500, 900]
    with pytest.raises(InvalidInputError):
        mem_store.prune_older_than(-1)

    jsonl_store = LocalJsonlPredictionStore(tmp_path / "audit.jsonl")
    assert jsonl_store.prune_older_than(500) == 0
    for rec in (r1, r2, r3):
        jsonl_store.save(rec)
    assert jsonl_store.prune_older_than(100) == 0
    assert jsonl_store.prune_older_than(600) == 2
    assert [r.timestamp_epoch_ms for r in jsonl_store.list_records()] == [900]
    with pytest.raises(InvalidInputError):
        jsonl_store.prune_older_than(-5)

    sqlite_store = SqlitePredictionStore(tmp_path / "audit.db")
    for rec in (r1, r2, r3):
        sqlite_store.save(rec)
    assert sqlite_store.prune_older_than(501) == 2
    assert [r.timestamp_epoch_ms for r in sqlite_store.list_records()] == [900]
    with pytest.raises(InvalidInputError):
        sqlite_store.prune_older_than(-10)
