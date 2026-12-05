import base64
from typing import TYPE_CHECKING

from plate_vision.config.schema import ServingConfig
from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.evaluation.shadow import ShadowPipelineRunner
from plate_vision.pipeline.runner import PipelineInferenceResult, PlatePredictionResult
from plate_vision.serving.app import AsgiTestClient, create_app

if TYPE_CHECKING:
    from plate_vision.utils.storage import PredictionCache, PredictionStorageProtocol


class _ServingPipelineStub:
    def __init__(self, plate_text: str, confidence: float, latency_ms: float) -> None:
        self.country_code = "TR"
        self.cache: PredictionCache[PipelineInferenceResult] | None = None
        self.storage: PredictionStorageProtocol | None = None
        self._plate_text = plate_text
        self._confidence = confidence
        self._latency_ms = latency_ms

    def predict_bytes(self, image_bytes: bytes) -> PipelineInferenceResult:
        _ = image_bytes
        return PipelineInferenceResult(
            plates=(
                PlatePredictionResult(
                    bbox=BoundingBox(x_min=5.0, y_min=5.0, x_max=45.0, y_max=20.0),
                    raw_text=self._plate_text,
                    plate_text=self._plate_text,
                    country_code="TR",
                    detection_confidence=self._confidence,
                    recognition_confidence=self._confidence,
                    combined_confidence=round(self._confidence * self._confidence, 6),
                    is_valid_format=True,
                    was_corrected=False,
                ),
            ),
            image_width=64,
            image_height=32,
            latency_ms=self._latency_ms,
        )


def test_serving_shadow_telemetry_unconfigured_and_active() -> None:
    png_bytes = encode_grayscale_png([[140 for _ in range(64)] for _ in range(32)])
    b64 = base64.b64encode(png_bytes).decode("ascii")

    unconfigured_app = create_app(
        config=ServingConfig(),
        pipeline=_ServingPipelineStub("34SVS06", 0.92, 8.0),
    )
    unconfigured_client = AsgiTestClient(unconfigured_app)
    assert unconfigured_client.get("/v1/shadow/summary").status_code == 503
    assert unconfigured_client.request("DELETE", "/v1/shadow/records").status_code == 503
    empty_recs = unconfigured_client.get("/v1/shadow/records")
    assert empty_recs.status_code == 200
    assert empty_recs.json() == {"records": [], "count": 0}
    assert unconfigured_client.get("/v1/shadow/records?limit=0").status_code == 422

    primary = _ServingPipelineStub("34SVS06", 0.92, 8.0)
    candidate = _ServingPipelineStub("34SVS06", 0.95, 9.0)
    shadow_runner = ShadowPipelineRunner(primary=primary, candidate=candidate)
    active_app = create_app(
        config=ServingConfig(),
        pipeline=primary,
        shadow_runner=shadow_runner,
    )
    client = AsgiTestClient(active_app)

    pred_json = client.post(
        "/v1/predict",
        json={"image_base64": b64, "mime_type": "image/png"},
    )
    assert pred_json.status_code == 200

    pred_upload = client.post(
        "/v1/predict/upload",
        raw_body=png_bytes,
        content_type="image/png",
    )
    assert pred_upload.status_code == 200

    summary_resp = client.get("/v1/shadow/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["total_samples"] == 2
    assert summary["agreement_rate"] == 1.0
    assert summary["promote_recommended"] is True

    records_resp = client.get("/v1/shadow/records?limit=1")
    assert records_resp.status_code == 200
    recs = records_resp.json()
    assert recs["count"] == 1
    assert recs["records"][0]["primary_plates"] == ["34SVS06"]
    assert recs["records"][0]["candidate_plates"] == ["34SVS06"]

    cleared = client.request("DELETE", "/v1/shadow/records")
    assert cleared.status_code == 200
    assert cleared.json()["cleared_count"] == 2
    assert client.get("/v1/shadow/summary").json()["total_samples"] == 0
