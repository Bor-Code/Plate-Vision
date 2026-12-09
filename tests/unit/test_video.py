import pytest

from plate_vision.data.models import BoundingBox
from plate_vision.pipeline.runner import PlatePredictionResult
from plate_vision.video.tracker import PlateTracker
from plate_vision.video.voting import TemporalVoter


def _make_pred(
    x_min: float,
    text: str,
    conf: float = 0.85,
    is_valid: bool = True,
) -> PlatePredictionResult:
    return PlatePredictionResult(
        bbox=BoundingBox(x_min=x_min, y_min=10.0, x_max=x_min + 80.0, y_max=40.0),
        detection_confidence=conf,
        recognition_confidence=conf,
        combined_confidence=conf,
        raw_text=text,
        plate_text=text,
        country_code="TR",
        is_valid_format=is_valid,
        was_corrected=False,
    )


def test_plate_tracker_validates_init_and_tracks_across_missed_frames() -> None:
    with pytest.raises(ValueError, match="iou_threshold"):
        PlateTracker(iou_threshold=0.0)
    with pytest.raises(ValueError, match="max_missed_frames"):
        PlateTracker(max_missed_frames=-1)
    with pytest.raises(ValueError, match="smoothing_alpha"):
        PlateTracker(smoothing_alpha=0.0)

    tracker = PlateTracker(iou_threshold=0.30, max_missed_frames=1, smoothing_alpha=0.50)
    f0 = tracker.update(0, [_make_pred(10.0, "34ABC123")])
    assert len(f0) == 1
    assert f0[0].track_id == 1

    f1 = tracker.update(1, [_make_pred(14.0, "34ABC123")])
    assert len(f1) == 1
    assert f1[0].track_id == 1
    assert f1[0].track_hits == 2

    f2_missed = tracker.update(2, [])
    assert len(f2_missed) == 0
    assert len(tracker.active_tracks()) == 1

    f3_expired = tracker.update(3, [])
    assert len(f3_expired) == 0
    assert len(tracker.active_tracks()) == 0


def test_temporal_voter_consensus_weights_valid_formats_and_window() -> None:
    with pytest.raises(ValueError, match="window_size"):
        TemporalVoter(window_size=0)
    with pytest.raises(ValueError, match="valid_format_bonus"):
        TemporalVoter(valid_format_bonus=0.5)

    voter = TemporalVoter(window_size=5, valid_format_bonus=1.5)
    with pytest.raises(KeyError):
        voter.get_consensus(99)

    voter.observe(1, _make_pred(10.0, "34AB", conf=0.70, is_valid=False))
    voter.observe(1, _make_pred(12.0, "34ABC123", conf=0.80, is_valid=True))
    res = voter.observe(1, _make_pred(14.0, "34ABC123", conf=0.90, is_valid=True))

    assert res.consensus_text == "34ABC123"
    assert res.is_valid_format is True
    assert res.vote_count == 3
    assert res.agreement_ratio == pytest.approx(2.0 / 3.0)


def test_plate_tracker_tracks_fast_approaching_vehicle_without_iou_overlap() -> None:
    with pytest.raises(ValueError, match="max_center_distance_ratio"):
        PlateTracker(max_center_distance_ratio=-0.1)

    tracker = PlateTracker(
        iou_threshold=0.30,
        max_missed_frames=2,
        smoothing_alpha=0.70,
        max_center_distance_ratio=1.6,
    )
    f0 = tracker.update(
        0,
        [
            PlatePredictionResult(
                bbox=BoundingBox(x_min=100.0, y_min=50.0, x_max=180.0, y_max=80.0),
                detection_confidence=0.80,
                recognition_confidence=0.80,
                combined_confidence=0.64,
                raw_text="34ABC123",
                plate_text="34ABC123",
                country_code="TR",
                is_valid_format=True,
                was_corrected=False,
            )
        ],
    )
    assert len(f0) == 1
    assert f0[0].track_id == 1

    f1 = tracker.update(
        1,
        [
            PlatePredictionResult(
                bbox=BoundingBox(x_min=190.0, y_min=60.0, x_max=290.0, y_max=98.0),
                detection_confidence=0.88,
                recognition_confidence=0.90,
                combined_confidence=0.79,
                raw_text="34ABC123",
                plate_text="34ABC123",
                country_code="TR",
                is_valid_format=True,
                was_corrected=False,
            )
        ],
    )
    assert len(f1) == 1
    assert f1[0].track_id == 1
    assert f1[0].track_hits == 2

    f2 = tracker.update(
        2,
        [
            PlatePredictionResult(
                bbox=BoundingBox(x_min=300.0, y_min=72.0, x_max=420.0, y_max=118.0),
                detection_confidence=0.92,
                recognition_confidence=0.95,
                combined_confidence=0.87,
                raw_text="34ABC123",
                plate_text="34ABC123",
                country_code="TR",
                is_valid_format=True,
                was_corrected=False,
            )
        ],
    )
    assert len(f2) == 1
    assert f2[0].track_id == 1
    assert f2[0].track_hits == 3


def test_temporal_voter_prefers_larger_closer_crop_over_distant_frame() -> None:
    voter = TemporalVoter(window_size=5, valid_format_bonus=1.25)
    distant = PlatePredictionResult(
        bbox=BoundingBox(x_min=10.0, y_min=10.0, x_max=30.0, y_max=20.0),
        detection_confidence=0.75,
        recognition_confidence=0.75,
        combined_confidence=0.75,
        raw_text="34WRONG1",
        plate_text="34WRONG1",
        country_code="TR",
        is_valid_format=True,
        was_corrected=False,
    )
    close_up = PlatePredictionResult(
        bbox=BoundingBox(x_min=10.0, y_min=10.0, x_max=170.0, y_max=70.0),
        detection_confidence=0.70,
        recognition_confidence=0.70,
        combined_confidence=0.70,
        raw_text="34SVS06",
        plate_text="34SVS06",
        country_code="TR",
        is_valid_format=True,
        was_corrected=False,
    )
    voter.observe(1, distant)
    res = voter.observe(1, close_up)
    assert res.consensus_text == "34SVS06"
