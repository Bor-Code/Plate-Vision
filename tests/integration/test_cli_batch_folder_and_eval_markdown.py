import csv
import json
from collections.abc import Sequence
from pathlib import Path

from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.detection.models import DetectionPrediction
from plate_vision.evaluation.cli import run_evaluate_cli
from plate_vision.pipeline.cli import run_predict_cli
from plate_vision.pipeline.runner import PlateVisionPipeline
from plate_vision.recognition.decoding import DecodedPlate


class _BatchCliDetector:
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


class _BatchCliRecognizer:
    def recognize(
        self,
        crop_pixels: Sequence[Sequence[int]],
        *,
        use_beam_search: bool = False,
    ) -> DecodedPlate:
        _ = (crop_pixels, use_beam_search)
        return DecodedPlate(text="34BAT071", confidence=0.94, token_indices=(1,))


def test_predict_cli_batch_folder_writes_json_csv_and_annotated_images(
    tmp_path: Path,
) -> None:
    png_bytes = encode_grayscale_png([[128 for _ in range(120)] for _ in range(48)])
    images_dir = tmp_path / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    (images_dir / "car_01.png").write_bytes(png_bytes)
    (images_dir / "car_02.png").write_bytes(png_bytes)

    out_json = tmp_path / "out" / "predictions.json"
    out_csv = tmp_path / "out" / "predictions.csv"
    annotated_dir = tmp_path / "out" / "annotated"

    pipeline = PlateVisionPipeline(
        detector=_BatchCliDetector(),
        recognizer=_BatchCliRecognizer(),
    )
    records = run_predict_cli(
        [
            "--images-dir",
            str(images_dir),
            "--output-json",
            str(out_json),
            "--output-csv",
            str(out_csv),
            "--save-annotated-dir",
            str(annotated_dir),
        ],
        pipeline_override=pipeline,
    )

    assert len(records) == 2
    assert out_json.is_file()
    assert out_csv.is_file()
    assert (annotated_dir / "0000_car_01.png").is_file()
    assert (annotated_dir / "0001_car_02.png").is_file()

    with out_csv.open("r", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2
    assert rows[0]["plate_text"] == "34BAT071"
    assert rows[1]["country_code"] == "TR"


def test_evaluate_cli_supports_pipeline_override_and_markdown_export(
    tmp_path: Path,
) -> None:
    png_bytes = encode_grayscale_png([[128 for _ in range(120)] for _ in range(48)])
    img_path = tmp_path / "sample.png"
    img_path.write_bytes(png_bytes)

    manifest_path = tmp_path / "test_manifest.jsonl"
    manifest_path.write_text(
        json.dumps(
            {
                "sample_id": "sample-1",
                "image_path": str(img_path),
                "plate_text": "34BAT071",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    eval_out = tmp_path / "eval_out"
    pipeline = PlateVisionPipeline(
        detector=_BatchCliDetector(),
        recognizer=_BatchCliRecognizer(),
    )
    report = run_evaluate_cli(
        [
            "--backend",
            "fast_alpr",
            "--test-manifest",
            str(manifest_path),
            "--output-dir",
            str(eval_out),
            "--write-markdown",
        ],
        pipeline_override=pipeline,
    )

    assert report.end_to_end.plate_level_accuracy == 1.0
    assert (eval_out / "evaluation_report.json").is_file()
    md_path = eval_out / "evaluation_summary.md"
    assert md_path.is_file()
    md_text = md_path.read_text(encoding="utf-8")
    assert "# Plate-Vision Evaluation Summary" in md_text
    assert "| Plate Level Accuracy | 1.0000 |" in md_text
