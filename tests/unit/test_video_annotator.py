from pathlib import Path

import pytest

from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline.rectification import decode_image_to_grayscale
from plate_vision.pipeline.runner import PlatePredictionResult
from plate_vision.utils.exceptions import InvalidInputError
from plate_vision.video.annotator import (
    AnnotatedFrameConfig,
    annotate_frame_bytes,
    export_annotated_frames,
)
from plate_vision.video.processor import VideoFrameInput, VideoFrameResult
from plate_vision.video.tracker import TrackedPlateDetection
from plate_vision.video.voting import StabilizedTrackPrediction


def _sample_prediction(plate_text: str = "34ANN001") -> PlatePredictionResult:
    return PlatePredictionResult(
        bbox=BoundingBox(x_min=10.0, y_min=10.0, x_max=80.0, y_max=34.0),
        detection_confidence=0.95,
        recognition_confidence=0.93,
        combined_confidence=0.94,
        raw_text=plate_text,
        plate_text=plate_text,
        country_code="TR",
        is_valid_format=True,
        was_corrected=False,
    )


def test_annotate_frame_bytes_opencv_and_grayscale_fallback() -> None:
    png_bytes = encode_grayscale_png([[40 for _ in range(120)] for _ in range(60)])
    pred = _sample_prediction()

    cv_bytes = annotate_frame_bytes(png_bytes, [pred], use_opencv=True)
    assert cv_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(cv_bytes) > 0

    no_label_bytes = annotate_frame_bytes(
        png_bytes,
        [pred],
        config=AnnotatedFrameConfig(draw_label=False),
        use_opencv=True,
    )
    assert no_label_bytes.startswith(b"\x89PNG\r\n\x1a\n")

    gray_bytes = annotate_frame_bytes(
        png_bytes,
        [pred],
        config=AnnotatedFrameConfig(line_thickness=1, grayscale_border_value=240),
        use_opencv=False,
    )
    assert gray_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    grid = decode_image_to_grayscale(gray_bytes)
    assert grid[10][10] == 240
    assert grid[34][80] == 240
    assert grid[0][0] == 40

    with pytest.raises(InvalidInputError):
        annotate_frame_bytes(b"", [pred])


def test_export_annotated_frames_writes_numbered_pngs_and_validates_lengths(
    tmp_path: Path,
) -> None:
    png_bytes = encode_grayscale_png([[50 for _ in range(120)] for _ in range(60)])
    pred = _sample_prediction("06VID002")
    frame_inputs = [
        VideoFrameInput(frame_index=0, timestamp_ms=0.0, image_bytes=png_bytes),
        VideoFrameInput(frame_index=2, timestamp_ms=80.0, image_bytes=png_bytes),
    ]
    frame_results = [
        VideoFrameResult(
            frame_index=0,
            timestamp_ms=0.0,
            tracked_detections=(
                TrackedPlateDetection(
                    track_id=1,
                    frame_index=0,
                    prediction=pred,
                    track_hits=1,
                ),
            ),
            stabilized_predictions=(
                StabilizedTrackPrediction(
                    track_id=1,
                    consensus_text="06VID002",
                    consensus_confidence=0.94,
                    is_valid_format=True,
                    vote_count=1,
                    agreement_ratio=1.0,
                ),
            ),
            frame_latency_ms=5.0,
        ),
        VideoFrameResult(
            frame_index=2,
            timestamp_ms=80.0,
            tracked_detections=(),
            stabilized_predictions=(),
            frame_latency_ms=4.0,
        ),
    ]

    out_dir = tmp_path / "annotated"
    written = export_annotated_frames(frame_inputs, frame_results, out_dir, use_opencv=False)
    assert len(written) == 2
    assert written[0].name == "frame_00000.png"
    assert written[1].name == "frame_00002.png"
    assert all(path.is_file() for path in written)

    with pytest.raises(InvalidInputError):
        export_annotated_frames(frame_inputs[:1], frame_results, out_dir)
