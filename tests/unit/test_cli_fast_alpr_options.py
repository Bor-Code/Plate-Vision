from pathlib import Path

import pytest

from plate_vision.pipeline.cli import build_predict_parser, run_predict_cli
from plate_vision.utils.exceptions import InvalidInputError
from plate_vision.video.cli import build_video_predict_parser, run_predict_video_cli


def test_predict_parsers_support_fast_alpr_backend_options() -> None:
    plate_parser = build_predict_parser()
    plate_args = plate_parser.parse_args(
        [
            "--backend",
            "fast_alpr",
            "--fast-alpr-detector-model",
            "yolo-v9-s-608-license-plate-end2end",
            "--fast-alpr-ocr-model",
            "cct-s-v2-global-model",
            "--image",
            "sample.png",
            "--output-json",
            "out.json",
        ]
    )
    assert plate_args.backend == "fast_alpr"
    assert plate_args.detector_onnx is None
    assert plate_args.recognizer_onnx is None
    assert plate_args.fast_alpr_detector_model == "yolo-v9-s-608-license-plate-end2end"
    assert plate_args.fast_alpr_ocr_model == "cct-s-v2-global-model"

    video_parser = build_video_predict_parser()
    video_args = video_parser.parse_args(
        [
            "--backend",
            "fast_alpr",
            "--frame",
            "frame_001.png",
            "--output-json",
            "video.json",
        ]
    )
    assert video_args.backend == "fast_alpr"
    assert video_args.detector_onnx is None
    assert video_args.recognizer_onnx is None


def test_predict_clis_require_onnx_paths_for_onnx_backend(tmp_path: Path) -> None:
    sample = tmp_path / "car.png"
    sample.write_bytes(b"placeholder")

    with pytest.raises(InvalidInputError, match="--detector-onnx"):
        run_predict_cli(
            [
                "--backend",
                "onnx",
                "--image",
                str(sample),
                "--output-json",
                str(tmp_path / "plate.json"),
            ]
        )

    with pytest.raises(InvalidInputError, match="--detector-onnx"):
        run_predict_video_cli(
            [
                "--backend",
                "onnx",
                "--frame",
                str(sample),
                "--output-json",
                str(tmp_path / "video.json"),
            ]
        )
