import base64
from typing import TYPE_CHECKING

from plate_vision.config.schema import ServingConfig
from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline.runner import PipelineInferenceResult, PlatePredictionResult
from plate_vision.serving.app import AsgiTestClient, create_app

if TYPE_CHECKING:
    from plate_vision.utils.storage import PredictionCache, PredictionStorageProtocol


class _StubCameraScanPipeline:
    def __init__(self, plate_text: str) -> None:
        self.country_code = "TR"
        self.cache: PredictionCache[PipelineInferenceResult] | None = None
        self.storage: PredictionStorageProtocol | None = None
        self._plate_text = plate_text

    def predict_bytes(self, image_bytes: bytes) -> PipelineInferenceResult:
        _ = image_bytes
        return PipelineInferenceResult(
            plates=(
                PlatePredictionResult(
                    bbox=BoundingBox(x_min=8.0, y_min=6.0, x_max=88.0, y_max=28.0),
                    raw_text=self._plate_text,
                    plate_text=self._plate_text,
                    country_code="TR",
                    detection_confidence=0.96,
                    recognition_confidence=0.95,
                    combined_confidence=0.912,
                    is_valid_format=True,
                    was_corrected=False,
                ),
            ),
            image_width=120,
            image_height=48,
            latency_ms=3.0,
        )


def test_camera_scan_frame_and_dispatch_history_api() -> None:
    app = create_app(
        config=ServingConfig(),
        pipeline=_StubCameraScanPipeline("34CAM99"),
    )
    client = AsgiTestClient(app)

    reg = client.post(
        "/v1/cameras",
        json={
            "camera_id": "north-entry",
            "name": "North Entry",
            "stream_url": "rtsp://127.0.0.1/north",
            "gate_direction": "entry",
            "auto_barrier": True,
            "country_code": "TR",
        },
    )
    assert reg.status_code == 200

    png_bytes = encode_grayscale_png([[128 for _ in range(120)] for _ in range(48)])
    b64 = base64.b64encode(png_bytes).decode("ascii")
    scan = client.post(
        "/v1/cameras/north-entry/scan-frame",
        json={"image_base64": b64, "mime_type": "image/png", "timestamp_ms": 1_700_000_000_000},
    )
    assert scan.status_code == 200
    scan_data = scan.json()
    assert scan_data["plates"][0]["plate_text"] == "34CAM99"
    assert scan_data["dispatch"]["barrier_action"] == "opened"

    hist = client.get("/v1/cameras/history?limit=10")
    assert hist.status_code == 200
    hist_data = hist.json()
    assert hist_data["count"] == 1
    assert hist_data["events"][0]["camera_id"] == "north-entry"
    assert hist_data["events"][0]["plate_text"] == "34CAM99"
