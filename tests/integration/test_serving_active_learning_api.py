import base64
from pathlib import Path

from plate_vision.config.schema import ServingConfig
from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline.runner import PipelineInferenceResult, PlatePredictionResult
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.utils.storage import (
    InMemoryPredictionStore,
    PredictionCache,
    PredictionStorageProtocol,
)


class _HardExampleStubPipeline:
    def __init__(self) -> None:
        self.country_code = "TR"
        self.storage: PredictionStorageProtocol | None = InMemoryPredictionStore()
        self.cache: PredictionCache[PipelineInferenceResult] | None = None

    def predict_bytes(self, image_bytes: bytes) -> PipelineInferenceResult:
        _ = image_bytes
        return PipelineInferenceResult(
            plates=(
                PlatePredictionResult(
                    bbox=BoundingBox(x_min=4.0, y_min=4.0, x_max=40.0, y_max=20.0),
                    raw_text="34BAD",
                    plate_text="34BAD",
                    country_code="TR",
                    detection_confidence=0.65,
                    recognition_confidence=0.58,
                    combined_confidence=0.377,
                    is_valid_format=False,
                    was_corrected=False,
                ),
            ),
            image_width=64,
            image_height=32,
            latency_ms=6.2,
        )


def test_serving_active_learning_queue_capture_export_and_clear(tmp_path: Path) -> None:
    png_bytes = encode_grayscale_png([[128 for _ in range(64)] for _ in range(32)])
    b64 = base64.b64encode(png_bytes).decode("ascii")

    app = create_app(
        config=ServingConfig(active_learning_export_dir=tmp_path),
        pipeline=_HardExampleStubPipeline(),
    )
    client = AsgiTestClient(app)

    initial = client.get("/v1/active-learning/queue")
    assert initial.status_code == 200
    assert initial.json()["count"] == 0
    assert initial.json()["total_enqueued"] == 0

    predict_resp = client.post(
        "/v1/predict",
        json={"image_base64": b64, "mime_type": "image/png"},
    )
    assert predict_resp.status_code == 200

    bad_limit = client.get("/v1/active-learning/queue?limit=0")
    assert bad_limit.status_code == 422

    queued = client.get("/v1/active-learning/queue?limit=10")
    assert queued.status_code == 200
    q_data = queued.json()
    assert q_data["count"] == 1
    assert q_data["total_enqueued"] == 1
    assert q_data["candidates"][0]["plate_text"] == "34BAD"

    export_file = tmp_path / "al_manifest.jsonl"
    exported = client.post(
        "/v1/active-learning/export",
        json={"output_path": str(export_file), "limit": 5},
    )
    assert exported.status_code == 200
    exp_data = exported.json()
    assert exp_data["exported_count"] == 1
    assert export_file.is_file()
    assert "34BAD" in export_file.read_text(encoding="utf-8")

    traversal_resp = client.post(
        "/v1/active-learning/export",
        json={"output_path": "../escape.jsonl", "limit": 5},
    )
    assert traversal_resp.status_code == 422
    assert traversal_resp.json()["error_code"] == "INVALID_INPUT_ERROR"

    outside_path = tmp_path.parent / "outside_manifest.jsonl"
    outside_resp = client.post(
        "/v1/active-learning/export",
        json={"output_path": str(outside_path), "limit": 5},
    )
    assert outside_resp.status_code == 422
    assert outside_resp.json()["error_code"] == "INVALID_INPUT_ERROR"

    cleared = client.request("DELETE", "/v1/active-learning/queue")
    assert cleared.status_code == 200
    assert cleared.json()["cleared_count"] == 1

    after_clear = client.get("/v1/active-learning/queue")
    assert after_clear.status_code == 200
    assert after_clear.json()["count"] == 0
