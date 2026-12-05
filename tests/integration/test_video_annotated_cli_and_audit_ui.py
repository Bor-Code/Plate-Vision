import json
from collections.abc import Sequence
from pathlib import Path

from plate_vision.config.schema import ServingConfig
from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.detection.models import DetectionPrediction
from plate_vision.pipeline.runner import PlateVisionPipeline
from plate_vision.recognition.decoding import DecodedPlate
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.video.cli import run_predict_video_cli


class _AnnotatedCliDetector:
    def detect(
        self,
        image_bytes: bytes,
        image_width: int,
        image_height: int,
    ) -> list[DetectionPrediction]:
        _ = (image_bytes, image_width, image_height)
        return [
            DetectionPrediction(
                bbox=BoundingBox(x_min=10.0, y_min=8.0, x_max=96.0, y_max=36.0),
                confidence=0.95,
                class_id=0,
            )
        ]


class _AnnotatedCliRecognizer:
    def recognize(
        self,
        crop_pixels: Sequence[Sequence[int]],
        *,
        use_beam_search: bool = False,
    ) -> DecodedPlate:
        _ = (crop_pixels, use_beam_search)
        return DecodedPlate(text="34EXP068", confidence=0.94, token_indices=(1,))


def test_predict_video_cli_saves_annotated_frames_and_reports_metadata(
    tmp_path: Path,
) -> None:
    png_bytes = encode_grayscale_png([[120 for _ in range(120)] for _ in range(48)])
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    for idx in range(2):
        (frames_dir / f"f_{idx}.png").write_bytes(png_bytes)

    annotated_dir = tmp_path / "annotated_out"
    report_path = tmp_path / "video_report.json"

    pipeline = PlateVisionPipeline(
        detector=_AnnotatedCliDetector(),
        recognizer=_AnnotatedCliRecognizer(),
    )
    payload = run_predict_video_cli(
        [
            "--frames-dir",
            str(frames_dir),
            "--save-annotated-dir",
            str(annotated_dir),
            "--output-json",
            str(report_path),
        ],
        pipeline_override=pipeline,
    )

    assert payload["annotated_dir"] == str(annotated_dir)
    assert payload["annotated_frames_count"] == 2
    saved_report = json.loads(report_path.read_text(encoding="utf-8"))
    assert saved_report["annotated_frames_count"] == 2
    assert (annotated_dir / "frame_00000.png").is_file()
    assert (annotated_dir / "frame_00001.png").is_file()


def test_web_ui_renders_audit_search_and_summary_controls() -> None:
    app = create_app(config=ServingConfig())
    client = AsgiTestClient(app)

    resp = client.get("/")
    assert resp.status_code == 200
    html_body = resp.text
    assert 'id="auditSummaryStrip"' in html_body
    assert 'id="auditSearchPlate"' in html_body
    assert 'id="searchAuditBtn"' in html_body
    assert 'id="clearAuditSearchBtn"' in html_body
    assert "/v1/audit/summary" in html_body
    assert "/v1/audit/search" in html_body
