from pathlib import Path

import pytest

from plate_vision.detection.models import DetectorMetrics
from plate_vision.evaluation.analyzer import render_evaluation_markdown
from plate_vision.evaluation.cli import run_evaluate_cli
from plate_vision.evaluation.models import (
    ConfusionPair,
    EndToEndMetrics,
    EvaluationReport,
    WorstSampleEntry,
)
from plate_vision.pipeline.cli import _collect_image_paths
from plate_vision.recognition.trainer import RecognizerEpochMetrics
from plate_vision.utils.exceptions import InvalidInputError


def test_render_evaluation_markdown_includes_all_sections() -> None:
    report = EvaluationReport(
        detector=DetectorMetrics(precision=0.95, recall=0.92, map50=0.94, map50_95=0.81),
        recognizer=RecognizerEpochMetrics(
            epoch=1,
            train_loss=0.1,
            val_loss=0.2,
            exact_match_accuracy=0.9,
            character_error_rate=0.05,
            positional_accuracy=0.93,
            learning_rate=0.001,
            amp_scale=1.0,
        ),
        end_to_end=EndToEndMetrics(
            plate_level_accuracy=0.88,
            latency_p50_ms=12.5,
            latency_p95_ms=25.0,
            throughput_fps=45.0,
        ),
        confusion_pairs=(ConfusionPair(target_char="B", predicted_char="8", count=3),),
        worst_samples=(
            WorstSampleEntry(
                sample_id="s1",
                target_text="34ABC123",
                predicted_text="34A8C123",
                edit_distance=1,
                character_error_rate=0.125,
                confidence=0.84,
            ),
        ),
    )

    markdown = render_evaluation_markdown(report)
    assert "# Plate-Vision Evaluation Summary" in markdown
    assert "| mAP@50 | 0.9400 |" in markdown
    assert "| Plate Level Accuracy | 0.8800 |" in markdown
    assert "| B | 8 | 3 |" in markdown
    assert "| s1 | 34ABC123 | 34A8C123 | 1 | 0.8400 |" in markdown


def test_collect_image_paths_and_evaluate_cli_validation(tmp_path: Path) -> None:
    with pytest.raises(InvalidInputError):
        _collect_image_paths(None, None)

    missing_file = tmp_path / "missing.png"
    with pytest.raises(InvalidInputError):
        _collect_image_paths([missing_file], None)

    missing_dir = tmp_path / "no_dir"
    with pytest.raises(InvalidInputError):
        _collect_image_paths(None, missing_dir)

    manifest = tmp_path / "manifest.jsonl"
    manifest.write_text("", encoding="utf-8")
    with pytest.raises(InvalidInputError):
        run_evaluate_cli(
            [
                "--test-manifest",
                str(manifest),
                "--output-dir",
                str(tmp_path / "eval_out"),
            ]
        )
