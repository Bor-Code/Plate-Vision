import argparse
import csv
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
from plate_vision.pipeline.runner import (
    PipelineInferenceResult,
    PlatePipelineProtocol,
    PlateVisionPipeline,
)
from plate_vision.utils.exceptions import InvalidInputError
from plate_vision.video.annotator import annotate_frame_bytes
from plate_vision.video.io import IMAGE_FRAME_EXTENSIONS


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
        default=None,
        help="Path to input image file (can be passed multiple times)",
    )
    parser.add_argument(
        "--images-dir",
        type=Path,
        default=None,
        help="Optional directory of vehicle images to batch process",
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
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=None,
        help="Optional path to write CSV summary rows",
    )
    parser.add_argument(
        "--save-annotated-dir",
        type=Path,
        default=None,
        help="Optional directory to write annotated PNG images",
    )
    return parser


def _collect_image_paths(
    image_paths: Sequence[Path] | None,
    images_dir: Path | None,
) -> list[Path]:
    collected: list[Path] = []
    if image_paths is not None:
        for path in image_paths:
            if not path.is_file():
                raise InvalidInputError(
                    f"Image file does not exist: {path}",
                    details={"path": str(path)},
                )
            collected.append(path)
    if images_dir is not None:
        if not images_dir.exists() or not images_dir.is_dir():
            raise InvalidInputError(
                f"Images directory does not exist: {images_dir}",
                details={"images_dir": str(images_dir)},
            )
        for path in sorted(images_dir.iterdir()):
            if path.is_file() and path.suffix.lower() in IMAGE_FRAME_EXTENSIONS:
                collected.append(path)
    if not collected:
        raise InvalidInputError("No image files provided via --image or --images-dir")
    return collected


def _write_predictions_csv(
    output_csv: Path,
    entries: Sequence[tuple[Path, PipelineInferenceResult]],
) -> None:
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "image_path",
                "plate_index",
                "plate_text",
                "raw_text",
                "country_code",
                "combined_confidence",
                "is_valid_format",
                "latency_ms",
            ]
        )
        for image_path, res in entries:
            if not res.plates:
                writer.writerow(
                    [
                        str(image_path),
                        -1,
                        "",
                        "",
                        "",
                        0.0,
                        False,
                        res.latency_ms,
                    ]
                )
                continue
            for idx, plate in enumerate(res.plates):
                writer.writerow(
                    [
                        str(image_path),
                        idx,
                        plate.plate_text,
                        plate.raw_text,
                        plate.country_code,
                        plate.combined_confidence,
                        plate.is_valid_format,
                        res.latency_ms,
                    ]
                )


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
    target_paths = _collect_image_paths(args.image, args.images_dir)

    records: list[dict[str, Any]] = []
    csv_entries: list[tuple[Path, PipelineInferenceResult]] = []
    if args.save_annotated_dir is not None:
        args.save_annotated_dir.mkdir(parents=True, exist_ok=True)

    for idx, image_path in enumerate(target_paths):
        raw_bytes = image_path.read_bytes()
        res = pipeline.predict_bytes(raw_bytes)
        csv_entries.append((image_path, res))
        record: dict[str, Any] = {
            "image_path": str(image_path),
            "result": res.model_dump(),
        }
        if args.save_annotated_dir is not None:
            annotated_bytes = annotate_frame_bytes(raw_bytes, res.plates)
            out_img = args.save_annotated_dir / f"{idx:04d}_{image_path.stem}.png"
            out_img.write_bytes(annotated_bytes)
            record["annotated_path"] = str(out_img)
        records.append(record)

    out_path: Path = args.output_json
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(records, indent=2), encoding="utf-8")
    if args.output_csv is not None:
        _write_predictions_csv(args.output_csv, csv_entries)
    return records


def main() -> None:
    run_predict_cli()


if __name__ == "__main__":
    main()
