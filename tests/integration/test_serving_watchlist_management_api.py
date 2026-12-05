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
        return DecodedPlate(text="34ABC123", confidence=0.96, token_indices=(1, 2))


def test_watchlist_management_endpoints_and_ui_controls() -> None:
    pipeline = PlateVisionPipeline(detector=_FakeDetector(), recognizer=_FakeRecognizer())
    app = create_app(config=ServingConfig(), pipeline=pipeline)
    client = AsgiTestClient(app)

    create_resp = client.post(
        "/v1/watchlist/entry",
        json={
            "plate_text": "34ABC123",
            "country_code": "TR",
            "category": "stolen",
            "note": "Reported stolen",
        },
    )
    assert create_resp.status_code == 200
    assert create_resp.json()["plate_text"] == "34ABC123"

    list_resp = client.get("/v1/watchlist/entries")
    assert list_resp.status_code == 200
    assert list_resp.json()["count"] == 1
    assert list_resp.json()["entries"][0]["category"] == "stolen"

    raw_png = encode_grayscale_png([[140 for _ in range(120)] for _ in range(48)])
    b64_png = base64.b64encode(raw_png).decode("ascii")
    scan_resp = client.post(
        "/v1/predict",
        json={"image_base64": b64_png, "mime_type": "image/png", "country_code": "TR"},
    )
    assert scan_resp.status_code == 200

    check_resp = client.post(
        "/v1/watchlist/check",
        json={"plate_text": "34 ABC 123", "country_code": "TR"},
    )
    assert check_resp.status_code == 200
    assert check_resp.json()["matched"] is True

    del_resp = client.request("DELETE", "/v1/watchlist/entry?plate_text=34ABC123&country_code=TR")
    assert del_resp.status_code == 200
    assert del_resp.json()["removed"] is True
    assert del_resp.json()["remaining_count"] == 0

    ui_resp = client.get("/")
    assert ui_resp.status_code == 200
    assert "/v1/watchlist/entry" in ui_resp.text
    assert "/v1/watchlist/entries" in ui_resp.text
    assert "Start Auto-Scan" in ui_resp.text
    assert "Export CSV" in ui_resp.text
