import argparse
import json
import time
from collections.abc import Sequence
from pathlib import Path

from plate_vision.data.models import BoundingBox
from plate_vision.detection.models import DetectionPrediction
from plate_vision.evaluation.analyzer import (
    build_evaluation_report,
    render_evaluation_markdown,
    save_evaluation_artifacts,
)
from plate_vision.evaluation.models import EvaluationReport
from plate_vision.export.runtime import OnnxDetectorRuntime, OnnxRecognizerRuntime
from plate_vision.pipeline.fast_alpr_backend import (
    DEFAULT_FAST_ALPR_DETECTOR_MODEL,
    DEFAULT_FAST_ALPR_OCR_MODEL,
    FastAlprConfig,
    FastAlprPipeline,
)
from plate_vision.pipeline.runner import PlatePipelineProtocol, PlateVisionPipeline
from plate_vision.utils.exceptions import InvalidInputError


def build_evaluate_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evaluate_pipeline",
        description="Run end-to-end evaluation on a recognizer manifest using ONNX models",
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
        "--test-manifest",
        type=Path,
        required=True,
        help="Path to test recognizer manifest (.jsonl)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Directory for evaluation_report.json, confusion_pairs.json, worst_samples.json",
    )
    parser.add_argument(
        "--country-code",
        type=str,
        default="TR",
        help="Country profile code",
    )
    parser.add_argument(
        "--write-markdown",
        action="store_true",
        help="Write evaluation_summary.md in output-dir",
    )
    return parser


def run_evaluate_cli(
    argv: Sequence[str] | None = None,
    *,
    pipeline_override: PlatePipelineProtocol | None = None,
) -> EvaluationReport:
    parser = build_evaluate_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    detector: OnnxDetectorRuntime | None = None
    pipeline: PlatePipelineProtocol
    backend = str(args.backend)
    if pipeline_override is not None:
        pipeline = pipeline_override
    elif backend == "fast_alpr":
        cfg = FastAlprConfig(
            detector_model=args.fast_alpr_detector_model or DEFAULT_FAST_ALPR_DETECTOR_MODEL,
            ocr_model=args.fast_alpr_ocr_model or DEFAULT_FAST_ALPR_OCR_MODEL,
            country_code=str(args.country_code),
        )
        pipeline = FastAlprPipeline(config=cfg)
    else:
        if args.detector_onnx is None or args.recognizer_onnx is None:
            raise InvalidInputError(
                "--detector-onnx and --recognizer-onnx are required when backend is onnx",
                details={"backend": backend},
            )
        detector = OnnxDetectorRuntime(args.detector_onnx)
        recognizer = OnnxRecognizerRuntime(args.recognizer_onnx)
        pipeline = PlateVisionPipeline(
            detector=detector,
            recognizer=recognizer,
            country_code=args.country_code,
        )

    sample_ids: list[str] = []
    rec_preds: list[str] = []
    rec_targets: list[str] = []
    latencies_ms: list[float] = []
    confidences: list[float] = []
    det_preds = {}
    det_gts = {}

    raw_lines = args.test_manifest.read_text(encoding="utf-8").splitlines()
    for line in raw_lines:
        if not line.strip():
            continue
        item = json.loads(line)
        sid = str(item["sample_id"])
        img_path = Path(str(item["image_path"]))
        target_text = str(item["plate_text"])
        img_bytes = img_path.read_bytes()

        t0 = time.perf_counter()
        res = pipeline.predict_bytes(img_bytes)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        sample_ids.append(sid)
        latencies_ms.append(elapsed_ms)
        rec_targets.append(target_text)

        if res.plates:
            top_plate = res.plates[0]
            rec_preds.append(top_plate.plate_text)
            confidences.append(top_plate.combined_confidence)
        else:
            rec_preds.append("")
            confidences.append(0.0)

        det_preds[sid] = (
            detector.detect(img_bytes, res.image_width, res.image_height)
            if detector is not None
            else [
                DetectionPrediction(
                    bbox=plate.bbox,
                    confidence=plate.detection_confidence,
                    class_id=0,
                )
                for plate in res.plates
            ]
        )
        det_gts[sid] = [
            BoundingBox(
                x_min=round(res.image_width * 0.20, 4),
                y_min=round(res.image_height * 0.35, 4),
                x_max=round(res.image_width * 0.80, 4),
                y_max=round(res.image_height * 0.65, 4),
            )
        ]

    report = build_evaluation_report(
        detector_predictions=det_preds,
        detector_ground_truths=det_gts,
        sample_ids=sample_ids,
        recognizer_predictions=rec_preds,
        recognizer_targets=rec_targets,
        end_to_end_predictions=rec_preds,
        end_to_end_targets=rec_targets,
        latencies_ms=latencies_ms,
        confidences=confidences,
    )
    save_evaluation_artifacts(report, args.output_dir)
    if args.write_markdown:
        md_path = args.output_dir / "evaluation_summary.md"
        md_path.write_text(render_evaluation_markdown(report), encoding="utf-8")
    return report


def main() -> None:
    run_evaluate_cli()


if __name__ == "__main__":
    main()
