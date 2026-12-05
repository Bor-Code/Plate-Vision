import base64
from collections.abc import Sequence

from plate_vision.config.schema import ServingConfig
from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.detection.models import DetectionPrediction
from plate_vision.pipeline.runner import PlateVisionPipeline
from plate_vision.pipeline.watchlist import (
    WatchlistCategory,
    WatchlistEntry,
    WatchlistMatcher,
)
from plate_vision.recognition.decoding import DecodedPlate
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.webhooks import (
    InMemoryWebhookTransport,
    WebhookAlertDispatcher,
)


class _AnnotatedApiDetector:
    def detect(
        self,
        image_bytes: bytes,
        image_width: int,
        image_height: int,
    ) -> list[DetectionPrediction]:
        _ = (image_bytes, image_width, image_height)
        return [
            DetectionPrediction(
                bbox=BoundingBox(x_min=10.0, y_min=8.0, x_max=96.0, y_max=36.0),
                confidence=0.95,
                class_id=0,
            )
        ]


class _AnnotatedApiRecognizer:
    def recognize(
        self,
        crop_pixels: Sequence[Sequence[int]],
        *,
        use_beam_search: bool = False,
    ) -> DecodedPlate:
        _ = (crop_pixels, use_beam_search)
        return DecodedPlate(text="34ANN072", confidence=0.94, token_indices=(1,))


def test_serving_annotated_predict_and_quality_assessment_endpoints() -> None:
    transport = InMemoryWebhookTransport(status_codes=(200,))
    dispatcher = WebhookAlertDispatcher(
        "https://hooks.local/annotated",
        "annotated-secret",
        transport=transport,
    )
    watchlist = WatchlistMatcher(
        entries=[
            WatchlistEntry(
                plate_text="34ANN072",
                country_code="TR",
                category=WatchlistCategory.VIP,
                note="VIP plate",
            )
        ]
    )
    app = create_app(
        config=ServingConfig(),
        pipeline=PlateVisionPipeline(
            detector=_AnnotatedApiDetector(),
            recognizer=_AnnotatedApiRecognizer(),
        ),
        watchlist=watchlist,
        webhook_dispatcher=dispatcher,
    )
    client = AsgiTestClient(app)

    grid = [[(x * 15 + y * 11) % 210 + 20 for x in range(120)] for y in range(48)]
    png_bytes = encode_grayscale_png(grid)
    b64_png = base64.b64encode(png_bytes).decode("ascii")

    annotated_resp = client.post(
        "/v1/predict/annotated",
        json={
            "image_base64": b64_png,
            "mime_type": "image/png",
            "country_code": "TR",
            "line_thickness": 3,
            "draw_label": True,
        },
    )
    assert annotated_resp.status_code == 200
    ann_data = annotated_resp.json()
    assert ann_data["mime_type"] == "image/png"
    assert ann_data["plates"][0]["plate_text"] == "34ANN072"
    decoded_png = base64.b64decode(ann_data["annotated_image_base64"])
    assert decoded_png.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(transport.sent_requests) == 1
    assert client.get("/v1/audit/recent").json()["count"] == 1

    quality_resp = client.post(
        "/v1/quality/assess",
        json={"image_base64": b64_png, "mime_type": "image/png"},
    )
    assert quality_resp.status_code == 200
    q_data = quality_resp.json()
    assert q_data["is_acceptable"] is True
    assert q_data["quality_score"] == 1.0

    bad_mime = client.post(
        "/v1/quality/assess",
        json={"image_base64": b64_png, "mime_type": "image/gif"},
    )
    assert bad_mime.status_code == 422

    metrics_text = client.get("/metrics").text
    assert 'route="/v1/predict/annotated",status="200"' in metrics_text
    assert 'route="/v1/quality/assess",status="200"' in metrics_text
