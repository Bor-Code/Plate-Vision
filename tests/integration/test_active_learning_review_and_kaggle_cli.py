import importlib.util
import json
from pathlib import Path
from typing import Any

from plate_vision.config.schema import ServingConfig
from plate_vision.data.active_learning import ActiveLearningQueue
from plate_vision.data.models import BoundingBox
from plate_vision.pipeline.runner import PlatePredictionResult
from plate_vision.serving.app import AsgiTestClient, create_app


def _load_kaggle_cli() -> Any:
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "train_kaggle_yolo_alpr.py"
    spec = importlib.util.spec_from_file_location("train_kaggle_yolo_alpr", script_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_active_learning_review_and_safe_export(tmp_path: Path) -> None:
    export_dir = tmp_path / "al_exports"
    queue = ActiveLearningQueue()
    queue.enqueue_plates(
        "sample-hard-1",
        [
            PlatePredictionResult(
                bbox=BoundingBox(x_min=5.0, y_min=5.0, x_max=80.0, y_max=30.0),
                detection_confidence=0.61,
                recognition_confidence=0.58,
                combined_confidence=0.60,
                raw_text="34ABCI23",
                plate_text="34ABC123",
                country_code="TR",
                is_valid_format=False,
                was_corrected=True,
            ),
            PlatePredictionResult(
                bbox=BoundingBox(x_min=85.0, y_min=5.0, x_max=150.0, y_max=30.0),
                detection_confidence=0.65,
                recognition_confidence=0.60,
                combined_confidence=0.62,
                raw_text="06NOISE",
                plate_text="06NOISE",
                country_code="TR",
                is_valid_format=False,
                was_corrected=False,
            ),
        ],
    )

    app = create_app(
        config=ServingConfig(active_learning_export_dir=export_dir),
        active_learning_queue=queue,
    )
    client = AsgiTestClient(app)

    admin_tok = client.post(
        "/v1/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["token"]
    op_tok = client.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    admin_headers = {"Authorization": f"Bearer {admin_tok}"}
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    assert (
        client.post(
            "/v1/active-learning/review",
            json={"sample_id": "sample-hard-1:0", "status": "approved"},
            headers=op_headers,
        ).status_code
        == 403
    )

    missing_corr = client.post(
        "/v1/active-learning/review",
        json={"sample_id": "sample-hard-1:0", "status": "corrected", "corrected_plate_text": " "},
        headers=admin_headers,
    )
    assert missing_corr.status_code == 422

    fixed = client.post(
        "/v1/active-learning/review",
        json={
            "sample_id": "sample-hard-1:0",
            "status": "corrected",
            "corrected_plate_text": "34 XYZ 999",
            "reviewer_note": "fixed glare",
        },
        headers=admin_headers,
    )
    assert fixed.status_code == 200
    assert fixed.json()["corrected_plate_text"] == "34 XYZ 999"

    rejected = client.post(
        "/v1/active-learning/review",
        json={"sample_id": "sample-hard-1:1", "status": "rejected"},
        headers=admin_headers,
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    unknown_resp = client.post(
        "/v1/active-learning/review",
        json={"sample_id": "nonexistent", "status": "approved"},
        headers=admin_headers,
    )
    assert unknown_resp.status_code == 422

    reviewed = client.get("/v1/active-learning/reviewed", headers=admin_headers)
    assert reviewed.status_code == 200
    assert reviewed.json()["count"] == 2

    # Path traversal blocked
    bad_export = client.post(
        "/v1/active-learning/reviewed/export",
        json={"output_path": "../escape.jsonl"},
        headers=admin_headers,
    )
    assert bad_export.status_code == 422

    exported = client.post(
        "/v1/active-learning/reviewed/export",
        json={"output_path": "reviewed_batch.jsonl"},
        headers=admin_headers,
    )
    assert exported.status_code == 200
    assert exported.json()["exported_count"] == 2
    out_file = export_dir / "reviewed_batch.jsonl"
    assert out_file.is_file()
    lines = [json.loads(line) for line in out_file.read_text(encoding="utf-8").splitlines()]
    assert lines[0]["corrected_plate_text"] == "34 XYZ 999"


def test_kaggle_yolo_training_dry_run_prepares_dataset(tmp_path: Path) -> None:
    from plate_vision.data.synthetic import encode_grayscale_png

    kaggle_dir = tmp_path / "kaggle_voc"
    img_dir = kaggle_dir / "images"
    ann_dir = kaggle_dir / "annotations"
    img_dir.mkdir(parents=True)
    ann_dir.mkdir(parents=True)

    for idx, plate in enumerate(("34KAG101", "06KAG202", "35KAG303", "16KAG404", "07KAG505")):
        img_path = img_dir / f"car_{idx}.png"
        img_path.write_bytes(encode_grayscale_png([[140 for _ in range(160)] for _ in range(80)]))
        xml_path = ann_dir / f"car_{idx}.xml"
        xml_path.write_text(
            f"""<annotation>
  <filename>{img_path.name}</filename>
  <size><width>160</width><height>80</height><depth>3</depth></size>
  <object>
    <name>{plate}</name>
    <bndbox><xmin>20</xmin><ymin>20</ymin><xmax>120</xmax><ymax>50</ymax></bndbox>
  </object>
</annotation>""",
            encoding="utf-8",
        )

    out_dir = tmp_path / "out_kaggle"
    kaggle_cli = _load_kaggle_cli()
    exit_code = kaggle_cli.main(
        [
            "--kaggle-dir",
            str(kaggle_dir),
            "--format",
            "pascal_voc_xml",
            "--country-code",
            "TR",
            "--output-dir",
            str(out_dir),
            "--epochs",
            "25",
            "--dry-run",
        ]
    )
    assert exit_code == 0
    plan_file = out_dir / "training_plan.json"
    assert plan_file.is_file()
    plan_data: dict[str, Any] = json.loads(plan_file.read_text(encoding="utf-8"))
    assert plan_data["total_loaded"] == 5
    assert plan_data["epochs"] == 25
    assert Path(plan_data["yolo_dataset_yaml"]).is_file()
