import base64
from typing import TYPE_CHECKING

from plate_vision.config.schema import ServingConfig
from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline.runner import PipelineInferenceResult, PlatePredictionResult
from plate_vision.serving.app import AsgiTestClient, create_app

if TYPE_CHECKING:
    from plate_vision.utils.storage import PredictionCache, PredictionStorageProtocol


class _MovingVehiclePipelineStub:
    def __init__(self) -> None:
        self.country_code = "TR"
        self.cache: PredictionCache[PipelineInferenceResult] | None = None
        self.storage: PredictionStorageProtocol | None = None
        self._call_idx = 0

    def predict_bytes(self, image_bytes: bytes) -> PipelineInferenceResult:
        _ = image_bytes
        shift = float(self._call_idx * 10)
        self._call_idx += 1
        return PipelineInferenceResult(
            plates=(
                PlatePredictionResult(
                    bbox=BoundingBox(
                        x_min=10.0 + shift,
                        y_min=10.0,
                        x_max=110.0 + shift,
                        y_max=30.0,
                    ),
                    raw_text="34SVS06",
                    plate_text="34SVS06",
                    country_code="TR",
                    detection_confidence=0.95,
                    recognition_confidence=0.96,
                    combined_confidence=0.912,
                    is_valid_format=True,
                    was_corrected=False,
                ),
            ),
            image_width=240,
            image_height=64,
            latency_ms=4.0,
        )


def test_serving_video_analytics_endpoint_speed_dwell_and_batch_limit() -> None:
    png_bytes = encode_grayscale_png([[128 for _ in range(120)] for _ in range(48)])
    b64 = base64.b64encode(png_bytes).decode("ascii")

    client = AsgiTestClient(
        create_app(
            config=ServingConfig(max_batch_size=4),
            pipeline=_MovingVehiclePipelineStub(),
        )
    )

    too_many = client.post(
        "/v1/predict/video/analytics",
        json={
            "frames": [{"image_base64": b64, "mime_type": "image/png"} for _ in range(5)],
            "fps": 10.0,
        },
    )
    assert too_many.status_code == 422

    resp = client.post(
        "/v1/predict/video/analytics",
        json={
            "frames": [{"image_base64": b64, "mime_type": "image/png"} for _ in range(3)],
            "fps": 10.0,
            "pixels_per_meter": 1.0,
            "speed_limit_kmh": 120.0,
        },
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["stream_summary"]["frames_processed"] == 3
    analytics = payload["analytics"]
    assert analytics["total_vehicles"] == 1
    assert analytics["speeding_count"] == 1
    assert analytics["country_distribution"] == {"TR": 1}
    assert analytics["track_summaries"][0]["plate_text"] == "34SVS06"
    assert analytics["track_summaries"][0]["estimated_speed_kmh"] > 120.0
    assert analytics["track_summaries"][0]["is_speeding"] is True
