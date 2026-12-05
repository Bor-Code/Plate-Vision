import base64
from collections.abc import Sequence

from plate_vision.config.schema import ServingConfig
from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.detection.models import DetectionPrediction
from plate_vision.pipeline.runner import PlateVisionPipeline
from plate_vision.recognition.decoding import DecodedPlate
from plate_vision.serving import AsgiTestClient, create_app


class _FakeDetector:
    def detect(
        self,
        image_bytes: bytes,
        image_width: int,
        image_height: int,
    ) -> list[DetectionPrediction]:
        _ = (image_bytes, image_width, image_height)
        return [
            DetectionPrediction(
                bbox=BoundingBox(x_min=10.0, y_min=8.0, x_max=90.0, y_max=36.0),
                confidence=0.95,
                class_id=0,
            )
        ]


class _FakeRecognizer:
    def recognize(
        self,
        crop_pixels: Sequence[Sequence[int]],
        *,
        use_beam_search: bool = False,
    ) -> DecodedPlate:
        _ = (crop_pixels, use_beam_search)
        return DecodedPlate(text="34XYZ99", confidence=0.92, token_indices=(1, 2))


def test_serving_privacy_redact_endpoint_and_ui_controls() -> None:
    pipeline = PlateVisionPipeline(detector=_FakeDetector(), recognizer=_FakeRecognizer())
    app = create_app(config=ServingConfig(), pipeline=pipeline)
    client = AsgiTestClient(app)

    raw_png = encode_grayscale_png([[160 for _ in range(120)] for _ in range(48)])
    b64_png = base64.b64encode(raw_png).decode("ascii")

    redact_resp = client.post(
        "/v1/privacy/redact",
        json={
            "image_base64": b64_png,
            "mime_type": "image/png",
            "country_code": "TR",
            "mode": "pixelate",
            "block_size": 8,
        },
    )
    assert redact_resp.status_code == 200
    payload = redact_resp.json()
    assert payload["redacted_count"] == 1
    assert payload["mode"] == "pixelate"
    assert payload["mime_type"] == "image/png"
    assert payload["plates"][0]["plate_text"] == "34XYZ99"

    out_png = base64.b64decode(payload["redacted_image_base64"])
    assert out_png.startswith(b"\x89PNG\r\n\x1a\n")

    ui_resp = client.get("/")
    assert ui_resp.status_code == 200
    assert "/v1/privacy/redact" in ui_resp.text
    assert "Redact Plates" in ui_resp.text
    assert "Download Redacted PNG" in ui_resp.text
