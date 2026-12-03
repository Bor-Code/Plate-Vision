from pathlib import Path

import pytest
from pydantic import ValidationError

from plate_vision.data import (
    AuditSeverity,
    BoundingBox,
    DatasetAuditThresholds,
    DatasetQualityAuditor,
    DatasetRecord,
    ImageMetadata,
    PlateAnnotation,
    SplitDataset,
    audit_dataset_records,
)


def _make_record(
    record_id: str,
    sha_char: str,
    country_code: str = "TR",
    source_dataset: str = "synthetic",
    bbox: BoundingBox | None = None,
    with_annotation: bool = True,
) -> DatasetRecord:
    box = bbox or BoundingBox(x_min=20.0, y_min=20.0, x_max=140.0, y_max=50.0)
    annotations = (
        (
            PlateAnnotation(
                plate_text="34ABC123",
                bbox=box,
                country_code=country_code,
            ),
        )
        if with_annotation
        else ()
    )
    return DatasetRecord(
        record_id=record_id,
        image=ImageMetadata(
            path=Path(f"{record_id}.png"),
            width=320,
            height=240,
            size_bytes=2048,
            sha256=sha_char * 64,
            mime_type="image/png",
        ),
        annotations=annotations,
        source_dataset=source_dataset,
        stratum_key=f"{country_code}_standard",
    )


def test_audit_passes_clean_records() -> None:
    records = [
        _make_record("rec-1", "a", country_code="TR"),
        _make_record("rec-2", "b", country_code="DE"),
    ]
    report = audit_dataset_records(records)
    assert report.passed is True
    assert report.total_records == 2
    assert report.total_annotations == 2
    assert report.duplicate_sha256_count == 0
    assert report.out_of_bounds_bbox_count == 0
    assert report.tiny_bbox_count == 0
    assert report.country_counts == {"DE": 1, "TR": 1}
    assert report.source_counts == {"synthetic": 2}
    assert report.min_bbox_aspect_ratio == 4.0
    assert report.max_bbox_aspect_ratio == 4.0
    assert report.findings == ()


def test_audit_flags_errors_for_duplicates_bounds_and_min_records() -> None:
    out_of_bounds = BoundingBox(x_min=10.0, y_min=10.0, x_max=400.0, y_max=280.0)
    records = [
        _make_record("rec-1", "a", bbox=out_of_bounds),
        _make_record("rec-2", "a"),
    ]
    auditor = DatasetQualityAuditor(DatasetAuditThresholds(min_records=5))
    report = auditor.audit(records)
    assert report.passed is False
    codes = {item.code: item.severity for item in report.findings}
    assert codes["insufficient_records"] is AuditSeverity.ERROR
    assert codes["duplicate_sha256_detected"] is AuditSeverity.ERROR
    assert codes["out_of_bounds_bboxes"] is AuditSeverity.ERROR


def test_audit_flags_warnings_and_respects_fail_on_warning() -> None:
    tiny_box = BoundingBox(x_min=10.0, y_min=10.0, x_max=16.0, y_max=14.0)
    records = [
        _make_record("rec-1", "a", country_code="TR", bbox=tiny_box),
        _make_record("rec-2", "b", country_code="TR"),
        _make_record("rec-3", "c", country_code="TR"),
        _make_record("rec-4", "d", country_code="DE"),
        _make_record("rec-5", "e", with_annotation=False),
    ]
    thresholds = DatasetAuditThresholds(
        max_empty_annotation_ratio=0.1,
        max_country_dominance_ratio=0.7,
        fail_on_warning=False,
    )
    warn_report = DatasetQualityAuditor(thresholds).audit(records)
    assert warn_report.passed is True
    assert warn_report.empty_annotation_records == 1
    assert warn_report.tiny_bbox_count == 1
    assert {item.code for item in warn_report.findings} == {
        "excessive_empty_annotations",
        "tiny_bounding_boxes",
        "country_imbalance",
    }

    strict_report = DatasetQualityAuditor(
        DatasetAuditThresholds(
            max_empty_annotation_ratio=0.1,
            max_country_dominance_ratio=0.7,
            fail_on_warning=True,
        )
    ).audit(records)
    assert strict_report.passed is False


def test_audit_splits_detects_cross_split_leakage_and_small_split() -> None:
    split_ds = SplitDataset(
        train=(_make_record("tr-1", "a"),),
        val=(_make_record("va-1", "a"),),
        test=(),
    )
    report = DatasetQualityAuditor(DatasetAuditThresholds(min_split_records=1)).audit_splits(
        split_ds
    )
    assert report.passed is False
    assert report.split_counts == {"train": 1, "val": 1, "test": 0}
    assert report.cross_split_leakage_sha256_count == 1
    codes = {item.code for item in report.findings}
    assert "cross_split_leakage" in codes
    assert "small_dataset_split" in codes


def test_audit_thresholds_forbid_extra_fields() -> None:
    with pytest.raises(ValidationError):
        DatasetAuditThresholds.model_validate({"unknown_field": 123})
