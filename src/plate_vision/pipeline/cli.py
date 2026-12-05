import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from plate_vision.export.runtime import OnnxDetectorRuntime, OnnxRecognizerRuntime
from plate_vision.pipeline.fast_alpr_backend import (
    DEFAULT_FAST_ALPR_DETECTOR_MODEL,
    DEFAULT_FAST_ALPR_OCR_MODEL,
    FastAlprConfig,
    FastAlprPipeline,
)
from plate_vision.pipeline.runner import PlatePipelineProtocol, PlateVisionPipeline
from plate_vision.utils.exceptions import InvalidInputError


def build_predict_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="predict_plate",
        description="Run license plate recognition on one or more images using ONNX models",
    )
    parser.add_argument(
        "--detector-onnx",
        type=Path,
        default=None,
        help="Path to detector.onnx (required for onnx backend)",
    )
    parser.add_argument(
        "--recognizer-onnx",
        type=Path,
        default=None,
        help="Path to recognizer.onnx (required for onnx backend)",
    )
    parser.add_argument(
        "--backend",
        type=str,
        choices=("onnx", "fast_alpr"),
        default="onnx",
        help="Inference backend engine",
    )
    parser.add_argument(
        "--fast-alpr-detector-model",
        type=str,
        default=None,
        help="Optional fast-alpr detector model name",
    )
    parser.add_argument(
        "--fast-alpr-ocr-model",
        type=str,
        default=None,
        help="Optional fast-alpr OCR model name",
    )
    parser.add_argument(
        "--image",
        type=Path,
        action="append",
        required=True,
        help="Path to input image file (can be passed multiple times)",
    )
    parser.add_argument(
        "--country-code",
        type=str,
        default="TR",
        help="Country profile code",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        required=True,
        help="Path to write JSON inference results",
    )
    return parser


def _build_cli_pipeline(
    args: argparse.Namespace,
    pipeline_override: PlatePipelineProtocol | None,
) -> PlatePipelineProtocol:
    if pipeline_override is not None:
        return pipeline_override
    backend = str(args.backend)
    if backend == "fast_alpr":
        cfg = FastAlprConfig(
            detector_model=args.fast_alpr_detector_model or DEFAULT_FAST_ALPR_DETECTOR_MODEL,
            ocr_model=args.fast_alpr_ocr_model or DEFAULT_FAST_ALPR_OCR_MODEL,
            country_code=str(args.country_code),
        )
        return FastAlprPipeline(config=cfg)
    if args.detector_onnx is None or args.recognizer_onnx is None:
        raise InvalidInputError(
            "--detector-onnx and --recognizer-onnx are required when backend is onnx",
            details={"backend": backend},
        )
    detector = OnnxDetectorRuntime(args.detector_onnx)
    recognizer = OnnxRecognizerRuntime(args.recognizer_onnx)
    return PlateVisionPipeline(
        detector=detector,
        recognizer=recognizer,
        country_code=args.country_code,
    )


def run_predict_cli(
    argv: Sequence[str] | None = None,
    *,
    pipeline_override: PlatePipelineProtocol | None = None,
) -> list[dict[str, Any]]:
    parser = build_predict_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    pipeline = _build_cli_pipeline(args, pipeline_override)

    records: list[dict[str, Any]] = []
    for image_path in args.image:
        raw_bytes = image_path.read_bytes()
        res = pipeline.predict_bytes(raw_bytes)
        records.append(
            {
                "image_path": str(image_path),
                "result": res.model_dump(),
            }
        )

    out_path: Path = args.output_json
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(records, indent=2), encoding="utf-8")
    return records


def main() -> None:
    run_predict_cli()


if __name__ == "__main__":
    main()
