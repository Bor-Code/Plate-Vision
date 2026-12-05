from dataclasses import dataclass
from pathlib import Path

import pytest

from plate_vision.data import (
    ActiveLearningConfig,
    ActiveLearningQueue,
    ActiveLearningSampler,
    BoundingBox,
    SelectionReason,
)
from plate_vision.utils import ConfigurationError, InvalidInputError


@dataclass(frozen=True)
class _PlateObservation:
    bbox: BoundingBox
    raw_text: str
    plate_text: str
    country_code: str
    detection_confidence: float
    recognition_confidence: float
    is_valid_format: bool
    was_corrected: bool


def test_active_learning_queue_enqueue_rank_export_and_clear(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError):
        ActiveLearningQueue(max_items=0)

    sampler = ActiveLearningSampler(
        config=ActiveLearningConfig(
            recognition_confidence_threshold=0.85,
            detection_confidence_threshold=0.80,
            max_candidates=10,
        )
    )
    queue = ActiveLearningQueue(sampler=sampler, max_items=3)

    easy = _PlateObservation(
        bbox=BoundingBox(x_min=1.0, y_min=1.0, x_max=20.0, y_max=10.0),
        raw_text="34SVS06",
        plate_text="34SVS06",
        country_code="TR",
        detection_confidence=0.95,
        recognition_confidence=0.98,
        is_valid_format=True,
        was_corrected=False,
    )
    assert queue.enqueue_plates("easy-1", (easy,)) == ()
    assert queue.size == 0

    with pytest.raises(InvalidInputError):
        queue.enqueue_plates("   ", (easy,))

    hard_a = _PlateObservation(
        bbox=BoundingBox(x_min=1.0, y_min=1.0, x_max=20.0, y_max=10.0),
        raw_text="34SVS0",
        plate_text="34SVS0",
        country_code="TR",
        detection_confidence=0.90,
        recognition_confidence=0.60,
        is_valid_format=False,
        was_corrected=False,
    )
    hard_b = _PlateObservation(
        bbox=BoundingBox(x_min=2.0, y_min=2.0, x_max=25.0, y_max=12.0),
        raw_text="34ABCI2",
        plate_text="34ABC12",
        country_code="TR",
        detection_confidence=0.70,
        recognition_confidence=0.82,
        is_valid_format=True,
        was_corrected=True,
    )
    hard_c = _PlateObservation(
        bbox=BoundingBox(x_min=3.0, y_min=3.0, x_max=30.0, y_max=15.0),
        raw_text="06XXX",
        plate_text="06XXX",
        country_code="TR",
        detection_confidence=0.50,
        recognition_confidence=0.50,
        is_valid_format=False,
        was_corrected=False,
    )
    hard_d = _PlateObservation(
        bbox=BoundingBox(x_min=4.0, y_min=4.0, x_max=32.0, y_max=16.0),
        raw_text="19TC007",
        plate_text="19TC007",
        country_code="TR",
        detection_confidence=0.75,
        recognition_confidence=0.79,
        is_valid_format=True,
        was_corrected=False,
    )

    added_pair = queue.enqueue_plates("pair-1", (hard_a, hard_b))
    assert len(added_pair) == 2
    assert added_pair[0].sample_id == "pair-1:0"
    assert SelectionReason.INVALID_PLATE_FORMAT in added_pair[0].reasons
    assert queue.enqueue_plates("single-c", (hard_c,))[0].sample_id == "single-c"
    queue.enqueue_plates("single-d", (hard_d,))
    assert queue.size == 3

    with pytest.raises(InvalidInputError):
        queue.top_candidates(limit=0)

    top_one = queue.top_candidates(limit=1)
    assert len(top_one) == 1
    assert top_one[0].plate_text == "06XXX"

    all_top = queue.top_candidates()
    assert len(all_top) == 3

    manifest_path, exported_count = queue.export_top_manifest(tmp_path / "hard.jsonl", limit=2)
    assert manifest_path.is_file()
    assert exported_count == 2
    lines = manifest_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2

    assert queue.clear() == 3
    assert queue.size == 0
    assert queue.top_candidates() == ()
