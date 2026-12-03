from collections import Counter
from collections.abc import Sequence
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.data.models import DatasetRecord, DatasetSplit, SplitDataset


class AuditSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class DatasetAuditThresholds(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    min_records: int = Field(default=1, ge=1)
    min_bbox_width_px: float = Field(default=12.0, gt=0.0)
    min_bbox_height_px: float = Field(default=6.0, gt=0.0)
    max_empty_annotation_ratio: float = Field(default=0.1, ge=0.0, le=1.0)
    max_country_dominance_ratio: float = Field(default=0.95, gt=0.0, le=1.0)
    max_sha256_duplicates: int = Field(default=0, ge=0)
    min_split_records: int = Field(default=1, ge=0)
    fail_on_warning: bool = False


class DatasetAuditFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str = Field(min_length=1)
    severity: AuditSeverity
    message: str = Field(min_length=1)
    details: dict[str, Any] = Field(default_factory=dict)


class DatasetQualityReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_records: int = Field(ge=0)
    total_annotations: int = Field(ge=0)
    empty_annotation_records: int = Field(ge=0)
    duplicate_sha256_count: int = Field(ge=0)
    out_of_bounds_bbox_count: int = Field(ge=0)
    tiny_bbox_count: int = Field(ge=0)
    country_counts: dict[str, int] = Field(default_factory=dict)
    source_counts: dict[str, int] = Field(default_factory=dict)
    split_counts: dict[str, int] = Field(default_factory=dict)
    cross_split_leakage_sha256_count: int = Field(ge=0)
    min_bbox_aspect_ratio: float = Field(ge=0.0)
    max_bbox_aspect_ratio: float = Field(ge=0.0)
    findings: tuple[DatasetAuditFinding, ...] = Field(default=())
    passed: bool


class DatasetQualityAuditor:
    def __init__(self, thresholds: DatasetAuditThresholds | None = None) -> None:
        self.thresholds = thresholds or DatasetAuditThresholds()

    def audit(self, records: Sequence[DatasetRecord]) -> DatasetQualityReport:
        return self._audit_records(records=records, split_dataset=None)

    def audit_splits(self, split_dataset: SplitDataset) -> DatasetQualityReport:
        all_records: list[DatasetRecord] = [
            *split_dataset.train,
            *split_dataset.val,
            *split_dataset.test,
        ]
        return self._audit_records(records=all_records, split_dataset=split_dataset)

    def _audit_records(
        self,
        records: Sequence[DatasetRecord],
        split_dataset: SplitDataset | None,
    ) -> DatasetQualityReport:
        total_records = len(records)
        total_annotations = 0
        empty_annotation_records = 0
        out_of_bounds_bbox_count = 0
        tiny_bbox_count = 0
        sha_counter: Counter[str] = Counter()
        country_counter: Counter[str] = Counter()
        source_counter: Counter[str] = Counter()
        aspect_ratios: list[float] = []

        for record in records:
            sha_counter[record.image.sha256] += 1
            source_counter[record.source_dataset] += 1
            if not record.annotations:
                empty_annotation_records += 1
                continue
            for ann in record.annotations:
                total_annotations += 1
                country_counter[ann.country_code] += 1
                bbox = ann.bbox
                if bbox.x_max > float(record.image.width) or bbox.y_max > float(
                    record.image.height
                ):
                    out_of_bounds_bbox_count += 1
                if (
                    bbox.width < self.thresholds.min_bbox_width_px
                    or bbox.height < self.thresholds.min_bbox_height_px
                ):
                    tiny_bbox_count += 1
                aspect_ratios.append(bbox.width / bbox.height)

        duplicate_sha256_count = sum(count - 1 for count in sha_counter.values() if count > 1)
        country_counts = dict(sorted(country_counter.items()))
        source_counts = dict(sorted(source_counter.items()))
        min_aspect = min(aspect_ratios) if aspect_ratios else 0.0
        max_aspect = max(aspect_ratios) if aspect_ratios else 0.0

        findings: list[DatasetAuditFinding] = []
        if total_records < self.thresholds.min_records:
            findings.append(
                DatasetAuditFinding(
                    code="insufficient_records",
                    severity=AuditSeverity.ERROR,
                    message=(
                        f"Dataset has {total_records} records, below minimum "
                        f"{self.thresholds.min_records}"
                    ),
                    details={
                        "total_records": total_records,
                        "min_records": self.thresholds.min_records,
                    },
                )
            )
        if duplicate_sha256_count > self.thresholds.max_sha256_duplicates:
            findings.append(
                DatasetAuditFinding(
                    code="duplicate_sha256_detected",
                    severity=AuditSeverity.ERROR,
                    message=(
                        f"Detected {duplicate_sha256_count} duplicate image hashes, above allowed "
                        f"{self.thresholds.max_sha256_duplicates}"
                    ),
                    details={
                        "duplicate_sha256_count": duplicate_sha256_count,
                        "max_sha256_duplicates": self.thresholds.max_sha256_duplicates,
                    },
                )
            )
        if out_of_bounds_bbox_count > 0:
            findings.append(
                DatasetAuditFinding(
                    code="out_of_bounds_bboxes",
                    severity=AuditSeverity.ERROR,
                    message=(
                        f"Found {out_of_bounds_bbox_count} bounding boxes exceeding image bounds"
                    ),
                    details={"out_of_bounds_bbox_count": out_of_bounds_bbox_count},
                )
            )
        if (
            total_records > 0
            and (empty_annotation_records / float(total_records))
            > self.thresholds.max_empty_annotation_ratio
        ):
            empty_ratio = empty_annotation_records / float(total_records)
            findings.append(
                DatasetAuditFinding(
                    code="excessive_empty_annotations",
                    severity=AuditSeverity.WARNING,
                    message=(
                        f"Empty annotation ratio {empty_ratio:.3f} exceeds "
                        f"{self.thresholds.max_empty_annotation_ratio:.3f}"
                    ),
                    details={
                        "empty_annotation_records": empty_annotation_records,
                        "empty_ratio": round(empty_ratio, 4),
                    },
                )
            )
        if tiny_bbox_count > 0:
            findings.append(
                DatasetAuditFinding(
                    code="tiny_bounding_boxes",
                    severity=AuditSeverity.WARNING,
                    message=(
                        f"Found {tiny_bbox_count} bounding boxes smaller than minimum thresholds"
                    ),
                    details={
                        "tiny_bbox_count": tiny_bbox_count,
                        "min_bbox_width_px": self.thresholds.min_bbox_width_px,
                        "min_bbox_height_px": self.thresholds.min_bbox_height_px,
                    },
                )
            )
        if len(country_counts) > 1 and total_annotations > 0:
            dominant_country, dominant_count = max(country_counts.items(), key=lambda item: item[1])
            dominance_ratio = dominant_count / float(total_annotations)
            if dominance_ratio > self.thresholds.max_country_dominance_ratio:
                findings.append(
                    DatasetAuditFinding(
                        code="country_imbalance",
                        severity=AuditSeverity.WARNING,
                        message=(
                            f"Country {dominant_country} accounts for {dominance_ratio:.3f} "
                            f"of annotations"
                        ),
                        details={
                            "dominant_country": dominant_country,
                            "dominance_ratio": round(dominance_ratio, 4),
                            "max_country_dominance_ratio": (
                                self.thresholds.max_country_dominance_ratio
                            ),
                        },
                    )
                )

        split_counts: dict[str, int] = {}
        cross_split_leakage_sha256_count = 0
        if split_dataset is not None:
            split_hashes: dict[DatasetSplit, set[str]] = {}
            for split in DatasetSplit:
                split_records = split_dataset.for_split(split)
                split_counts[split.value] = len(split_records)
                split_hashes[split] = {rec.image.sha256 for rec in split_records}
                if len(split_records) < self.thresholds.min_split_records:
                    findings.append(
                        DatasetAuditFinding(
                            code="small_dataset_split",
                            severity=AuditSeverity.WARNING,
                            message=(
                                f"Split {split.value} has {len(split_records)} records, below "
                                f"{self.thresholds.min_split_records}"
                            ),
                            details={
                                "split": split.value,
                                "count": len(split_records),
                                "min_split_records": self.thresholds.min_split_records,
                            },
                        )
                    )
            leaked_hashes = (
                (split_hashes[DatasetSplit.TRAIN] & split_hashes[DatasetSplit.VAL])
                | (split_hashes[DatasetSplit.TRAIN] & split_hashes[DatasetSplit.TEST])
                | (split_hashes[DatasetSplit.VAL] & split_hashes[DatasetSplit.TEST])
            )
            cross_split_leakage_sha256_count = len(leaked_hashes)
            if cross_split_leakage_sha256_count > 0:
                findings.append(
                    DatasetAuditFinding(
                        code="cross_split_leakage",
                        severity=AuditSeverity.ERROR,
                        message=(
                            f"Detected {cross_split_leakage_sha256_count} image hashes shared "
                            "across splits"
                        ),
                        details={
                            "cross_split_leakage_sha256_count": cross_split_leakage_sha256_count,
                        },
                    )
                )

        has_error = any(item.severity is AuditSeverity.ERROR for item in findings)
        has_warning = any(item.severity is AuditSeverity.WARNING for item in findings)
        passed = not has_error and not (self.thresholds.fail_on_warning and has_warning)

        return DatasetQualityReport(
            total_records=total_records,
            total_annotations=total_annotations,
            empty_annotation_records=empty_annotation_records,
            duplicate_sha256_count=duplicate_sha256_count,
            out_of_bounds_bbox_count=out_of_bounds_bbox_count,
            tiny_bbox_count=tiny_bbox_count,
            country_counts=country_counts,
            source_counts=source_counts,
            split_counts=split_counts,
            cross_split_leakage_sha256_count=cross_split_leakage_sha256_count,
            min_bbox_aspect_ratio=round(min_aspect, 4),
            max_bbox_aspect_ratio=round(max_aspect, 4),
            findings=tuple(findings),
            passed=passed,
        )


def audit_dataset_records(
    records: Sequence[DatasetRecord],
    thresholds: DatasetAuditThresholds | None = None,
) -> DatasetQualityReport:
    return DatasetQualityAuditor(thresholds=thresholds).audit(records)


__all__ = [
    "AuditSeverity",
    "DatasetAuditFinding",
    "DatasetAuditThresholds",
    "DatasetQualityAuditor",
    "DatasetQualityReport",
    "audit_dataset_records",
]
