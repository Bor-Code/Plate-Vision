import json
import threading
import time
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.data.models import BoundingBox
from plate_vision.utils.exceptions import ConfigurationError, DataIOError, InvalidInputError


class SelectionReason(StrEnum):
    LOW_RECOGNITION_CONFIDENCE = "low_recognition_confidence"
    LOW_DETECTION_CONFIDENCE = "low_detection_confidence"
    INVALID_PLATE_FORMAT = "invalid_plate_format"
    CONFUSION_CORRECTED = "confusion_corrected"


ReviewDecisionStatus = Literal["approved", "corrected", "rejected"]


class LabeledReviewRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sample_id: str = Field(min_length=1)
    bbox: BoundingBox
    original_plate_text: str
    corrected_plate_text: str
    country_code: str = Field(min_length=2)
    status: ReviewDecisionStatus
    reviewer_note: str = ""
    reviewed_at_ms: int = Field(ge=0)


class ActiveLearningConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    recognition_confidence_threshold: float = Field(default=0.80, gt=0.0, lt=1.0)
    detection_confidence_threshold: float = Field(default=0.75, gt=0.0, lt=1.0)
    invalid_format_penalty: float = Field(default=0.35, ge=0.0, le=1.0)
    confusion_correction_penalty: float = Field(default=0.15, ge=0.0, le=1.0)
    max_candidates: int = Field(default=100, ge=1)
    deduplicate_by_plate_text: bool = Field(default=True)


class HardExampleCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sample_id: str = Field(min_length=1)
    bbox: BoundingBox
    raw_text: str
    plate_text: str
    country_code: str = Field(min_length=2)
    detection_confidence: float = Field(ge=0.0, le=1.0)
    recognition_confidence: float = Field(ge=0.0, le=1.0)
    is_valid_format: bool
    was_corrected: bool
    priority_score: float = Field(ge=0.0, le=2.0)
    reasons: tuple[SelectionReason, ...] = Field(min_length=1)


class ActiveLearningSampler:
    def __init__(self, config: ActiveLearningConfig | None = None) -> None:
        self.config = config if config is not None else ActiveLearningConfig()

    def evaluate_prediction(
        self,
        *,
        sample_id: str,
        bbox: BoundingBox,
        raw_text: str,
        plate_text: str,
        country_code: str,
        detection_confidence: float,
        recognition_confidence: float,
        is_valid_format: bool,
        was_corrected: bool,
    ) -> HardExampleCandidate | None:
        reasons: list[SelectionReason] = []
        uncertainty = 1.0 - min(1.0, max(0.0, recognition_confidence * detection_confidence))
        score = uncertainty

        if recognition_confidence < self.config.recognition_confidence_threshold:
            reasons.append(SelectionReason.LOW_RECOGNITION_CONFIDENCE)
        if detection_confidence < self.config.detection_confidence_threshold:
            reasons.append(SelectionReason.LOW_DETECTION_CONFIDENCE)
        if not is_valid_format:
            reasons.append(SelectionReason.INVALID_PLATE_FORMAT)
            score += self.config.invalid_format_penalty
        if was_corrected:
            reasons.append(SelectionReason.CONFUSION_CORRECTED)
            score += self.config.confusion_correction_penalty

        if not reasons:
            return None

        return HardExampleCandidate(
            sample_id=sample_id,
            bbox=bbox,
            raw_text=raw_text,
            plate_text=plate_text,
            country_code=country_code,
            detection_confidence=round(detection_confidence, 6),
            recognition_confidence=round(recognition_confidence, 6),
            is_valid_format=is_valid_format,
            was_corrected=was_corrected,
            priority_score=round(min(2.0, max(0.0, score)), 6),
            reasons=tuple(reasons),
        )

    def select_top_candidates(
        self,
        candidates: Sequence[HardExampleCandidate],
    ) -> tuple[HardExampleCandidate, ...]:
        ordered = sorted(
            candidates,
            key=lambda item: (-item.priority_score, item.sample_id),
        )
        selected: list[HardExampleCandidate] = []
        seen_texts: set[str] = set()

        for candidate in ordered:
            norm_key = candidate.plate_text.strip().upper()
            if self.config.deduplicate_by_plate_text and norm_key and norm_key in seen_texts:
                continue
            if norm_key:
                seen_texts.add(norm_key)
            selected.append(candidate)
            if len(selected) >= self.config.max_candidates:
                break

        return tuple(selected)

    @staticmethod
    def export_manifest(
        candidates: Sequence[HardExampleCandidate],
        output_path: Path,
    ) -> Path:
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            lines = [
                json.dumps(item.model_dump(mode="json"), sort_keys=True) for item in candidates
            ]
            content = "\n".join(lines) + ("\n" if lines else "")
            output_path.write_text(content, encoding="utf-8")
        except OSError as exc:
            raise DataIOError(
                f"Failed to write active learning manifest to {output_path}",
                details={"path": str(output_path), "reason": str(exc)},
            ) from exc
        return output_path


class PlateObservationProtocol(Protocol):
    @property
    def bbox(self) -> BoundingBox: ...

    @property
    def raw_text(self) -> str: ...

    @property
    def plate_text(self) -> str: ...

    @property
    def country_code(self) -> str: ...

    @property
    def detection_confidence(self) -> float: ...

    @property
    def recognition_confidence(self) -> float: ...

    @property
    def is_valid_format(self) -> bool: ...

    @property
    def was_corrected(self) -> bool: ...


class ActiveLearningQueue:
    def __init__(
        self,
        sampler: ActiveLearningSampler | None = None,
        *,
        max_items: int = 5_000,
    ) -> None:
        if max_items < 1:
            raise ConfigurationError(
                "max_items must be >= 1",
                details={"max_items": max_items},
            )
        self.sampler = sampler if sampler is not None else ActiveLearningSampler()
        self.max_items = max_items
        self._candidates: list[HardExampleCandidate] = []
        self._reviewed: list[LabeledReviewRecord] = []
        self._lock = threading.Lock()

    @property
    def size(self) -> int:
        return len(self._candidates)

    def enqueue_plates(
        self,
        sample_id: str,
        plates: Sequence[PlateObservationProtocol],
    ) -> tuple[HardExampleCandidate, ...]:
        clean_id = sample_id.strip()
        if not clean_id:
            raise InvalidInputError("sample_id must not be empty")
        added: list[HardExampleCandidate] = []
        for idx, plate in enumerate(plates):
            item_id = clean_id if len(plates) == 1 else f"{clean_id}:{idx}"
            candidate = self.sampler.evaluate_prediction(
                sample_id=item_id,
                bbox=plate.bbox,
                raw_text=plate.raw_text,
                plate_text=plate.plate_text,
                country_code=plate.country_code,
                detection_confidence=plate.detection_confidence,
                recognition_confidence=plate.recognition_confidence,
                is_valid_format=plate.is_valid_format,
                was_corrected=plate.was_corrected,
            )
            if candidate is not None:
                if len(self._candidates) >= self.max_items:
                    self._candidates.pop(0)
                self._candidates.append(candidate)
                added.append(candidate)
        return tuple(added)

    def top_candidates(self, limit: int | None = None) -> tuple[HardExampleCandidate, ...]:
        if limit is not None and limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        selected = self.sampler.select_top_candidates(self._candidates)
        if limit is not None:
            return selected[:limit]
        return selected

    def export_top_manifest(
        self,
        output_path: Path,
        limit: int | None = None,
    ) -> tuple[Path, int]:
        selected = self.top_candidates(limit=limit)
        written = self.sampler.export_manifest(selected, output_path)
        return written, len(selected)

    def clear(self) -> int:
        with self._lock:
            cleared = len(self._candidates)
            self._candidates.clear()
            return cleared

    def review_candidate(
        self,
        sample_id: str,
        *,
        status: ReviewDecisionStatus,
        corrected_plate_text: str | None = None,
        country_code: str | None = None,
        reviewer_note: str = "",
    ) -> LabeledReviewRecord:
        clean_id = sample_id.strip()
        if not clean_id:
            raise InvalidInputError("sample_id must not be empty")
        with self._lock:
            target_idx = next(
                (idx for idx, item in enumerate(self._candidates) if item.sample_id == clean_id),
                None,
            )
            if target_idx is None:
                raise InvalidInputError(
                    f"Unknown active learning sample_id: {clean_id}",
                    details={"sample_id": clean_id},
                )
            candidate = self._candidates.pop(target_idx)
            clean_corrected = (
                corrected_plate_text.strip().upper() if corrected_plate_text is not None else ""
            )
            if status == "corrected" and not clean_corrected:
                self._candidates.insert(target_idx, candidate)
                raise InvalidInputError(
                    "corrected_plate_text is required when status is 'corrected'",
                    details={"sample_id": clean_id},
                )
            resolved_text = clean_corrected if clean_corrected else candidate.plate_text
            resolved_country = (
                country_code.strip().upper()
                if country_code is not None and country_code.strip()
                else candidate.country_code
            )
            record = LabeledReviewRecord(
                sample_id=candidate.sample_id,
                bbox=candidate.bbox,
                original_plate_text=candidate.plate_text,
                corrected_plate_text=resolved_text,
                country_code=resolved_country,
                status=status,
                reviewer_note=reviewer_note.strip(),
                reviewed_at_ms=int(time.time() * 1000),
            )
            self._reviewed.append(record)
            return record

    def reviewed_records(self, limit: int | None = None) -> tuple[LabeledReviewRecord, ...]:
        if limit is not None and limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        with self._lock:
            items = list(self._reviewed)
            if limit is not None:
                items = items[-limit:]
            return tuple(items)

    def export_reviewed_manifest(
        self,
        output_path: Path,
        limit: int | None = None,
    ) -> tuple[Path, int]:
        selected = self.reviewed_records(limit=limit)
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            lines = [json.dumps(item.model_dump(mode="json"), sort_keys=True) for item in selected]
            content = "\n".join(lines) + ("\n" if lines else "")
            output_path.write_text(content, encoding="utf-8")
        except OSError as exc:
            raise DataIOError(
                f"Failed to write reviewed manifest to {output_path}",
                details={"path": str(output_path), "reason": str(exc)},
            ) from exc
        return output_path, len(selected)


__all__ = [
    "ActiveLearningConfig",
    "ActiveLearningQueue",
    "ActiveLearningSampler",
    "HardExampleCandidate",
    "LabeledReviewRecord",
    "PlateObservationProtocol",
    "ReviewDecisionStatus",
    "SelectionReason",
]
