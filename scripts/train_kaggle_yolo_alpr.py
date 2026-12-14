import argparse
import importlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from plate_vision.config.schema import DatasetSplitRatios
from plate_vision.data.adapters import RealDatasetFormat, load_real_dataset
from plate_vision.data.deduplication import deduplicate_records
from plate_vision.data.exporters import export_recognizer_manifests, export_yolo_dataset
from plate_vision.data.splitter import stratified_split
from plate_vision.utils.exceptions import InvalidInputError


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="train_kaggle_yolo_alpr",
        description="Prepare a Kaggle license-plate dataset and train/export a YOLO detector.",
    )
    parser.add_argument(
        "--kaggle-dir",
        type=Path,
        required=True,
        help="Path to the extracted Kaggle license-plate dataset directory.",
    )
    parser.add_argument(
        "--format",
        dest="dataset_format",
        type=str,
        choices=tuple(fmt.value for fmt in RealDatasetFormat),
        default=RealDatasetFormat.PASCAL_VOC_XML.value,
        help="Annotation format inside --kaggle-dir.",
    )
    parser.add_argument("--country-code", type=str, default="TR")
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/kaggle_yolo"))
    parser.add_argument("--model", type=str, default="yolo11s.pt")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Prepare splits, export YOLO dataset YAML + training_plan.json, and exit cleanly.",
    )
    return parser.parse_args(list(argv) if argv is not None else None)


def prepare_and_plan_kaggle_training(args: argparse.Namespace) -> dict[str, Any]:
    if int(args.epochs) < 1 or int(args.imgsz) < 64:
        raise InvalidInputError(
            "epochs must be >= 1 and imgsz must be >= 64",
            details={"epochs": args.epochs, "imgsz": args.imgsz},
        )
    real_fmt = RealDatasetFormat(str(args.dataset_format))
    records = load_real_dataset(
        Path(args.kaggle_dir),
        real_fmt,
        default_country_code=str(args.country_code),
    )
    if not records:
        raise InvalidInputError(
            "No dataset records found in --kaggle-dir",
            details={"kaggle_dir": str(args.kaggle_dir), "format": real_fmt.value},
        )
    dedup = deduplicate_records(records)
    splits = stratified_split(dedup.unique_records, DatasetSplitRatios(), seed=int(args.seed))
    output_dir = Path(args.output_dir)
    yolo_yaml = export_yolo_dataset(splits, output_dir / "yolo")
    rec_manifests = export_recognizer_manifests(splits, output_dir / "recognizer")

    plan: dict[str, Any] = {
        "kaggle_dir": str(args.kaggle_dir),
        "dataset_format": real_fmt.value,
        "country_code": str(args.country_code).strip().upper(),
        "total_loaded": len(records),
        "unique_records": len(dedup.unique_records),
        "train_count": len(splits.train),
        "val_count": len(splits.val),
        "test_count": len(splits.test),
        "yolo_dataset_yaml": str(yolo_yaml),
        "recognizer_manifests": {k.value: str(v) for k, v in rec_manifests.items()},
        "model": str(args.model),
        "epochs": int(args.epochs),
        "imgsz": int(args.imgsz),
        "dry_run": bool(args.dry_run),
        "recommended_cli": (
            f"yolo detect train data={yolo_yaml} model={args.model} "
            f"epochs={int(args.epochs)} imgsz={int(args.imgsz)} project={output_dir / 'runs'}"
        ),
    }
    plan_path = output_dir / "training_plan.json"
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    plan["training_plan_path"] = str(plan_path)
    return plan


def run_kaggle_training(args: argparse.Namespace) -> dict[str, Any]:
    plan = prepare_and_plan_kaggle_training(args)
    if bool(args.dry_run):
        return plan
    try:
        ultralytics_mod = importlib.import_module("ultralytics")
    except ImportError as exc:
        msg = (
            "ultralytics is required when running without --dry-run. "
            "Install it in a GPU/Colab environment with: pip install ultralytics"
        )
        raise RuntimeError(msg) from exc

    yolo_cls = ultralytics_mod.YOLO
    model = yolo_cls(str(args.model))
    model.train(
        data=plan["yolo_dataset_yaml"],
        epochs=int(args.epochs),
        imgsz=int(args.imgsz),
        project=str(Path(args.output_dir) / "runs"),
        name="kaggle_plate_detector",
    )
    exported_onnx = model.export(format="onnx", imgsz=int(args.imgsz), simplify=True)
    plan["exported_onnx"] = str(exported_onnx)
    return plan


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    plan = run_kaggle_training(args)
    print(json.dumps(plan, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
