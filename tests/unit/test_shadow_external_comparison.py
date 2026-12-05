from typing import TYPE_CHECKING

import pytest

from plate_vision.data.models import BoundingBox
from plate_vision.evaluation.shadow import ShadowPipelineRunner
from plate_vision.pipeline.runner import PipelineInferenceResult, PlatePredictionResult
from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.utils.storage import PredictionCache, PredictionStorageProtocol


class _ProtocolPipelineStub:
    def __init__(self, plate_text: str, confidence: float, latency_ms: float) -> None:
        self.country_code = "TR"
        self.cache: PredictionCache[PipelineInferenceResult] | None = None
        self.storage: PredictionStorageProtocol | None = None
        self._plate_text = plate_text
        self._confidence = confidence
        self._latency_ms = latency_ms

    def predict_bytes(self, image_bytes: bytes) -> PipelineInferenceResult:
        _ = image_bytes
        return PipelineInferenceResult(
            plates=(
                PlatePredictionResult(
                    bbox=BoundingBox(x_min=2.0, y_min=2.0, x_max=22.0, y_max=12.0),
                    raw_text=self._plate_text,
                    plate_text=self._plate_text,
                    country_code="TR",
                    detection_confidence=self._confidence,
                    recognition_confidence=self._confidence,
                    combined_confidence=round(self._confidence * self._confidence, 6),
                    is_valid_format=True,
                    was_corrected=False,
                ),
            ),
            image_width=64,
            image_height=32,
            latency_ms=self._latency_ms,
        )


def test_shadow_record_external_comparison_and_clear_records() -> None:
    primary = _ProtocolPipelineStub("34SVS06", 0.90, 10.0)
    candidate_match = _ProtocolPipelineStub("34SVS06", 0.95, 11.0)
    runner = ShadowPipelineRunner(primary=primary, candidate=candidate_match)

    with pytest.raises(InvalidInputError):
        runner.record_external_comparison("   ", primary.predict_bytes(b"img"), b"img")

    primary_res = primary.predict_bytes(b"img-1")
    rec_match = runner.record_external_comparison("sample-1", primary_res, b"img-1")
    assert rec_match.sample_id == "sample-1"
    assert rec_match.exact_agreement is True
    assert rec_match.primary_plates == ("34SVS06",)
    assert rec_match.candidate_plates == ("34SVS06",)

    runner.candidate = _ProtocolPipelineStub("06ANK001", 0.80, 14.0)
    rec_diff = runner.record_external_comparison("sample-2", primary_res, b"img-2")
    assert rec_diff.exact_agreement is False
    assert rec_diff.candidate_plates == ("06ANK001",)

    summary = runner.summarize()
    assert summary.total_samples == 2
    assert summary.agreement_rate == 0.5
    assert summary.disagreed_sample_ids == ("sample-2",)
    assert summary.promote_recommended is False

    assert runner.clear_records() == 2
    assert runner.records() == ()
    assert runner.clear_records() == 0
