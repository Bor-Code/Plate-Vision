import base64
import json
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
    verify_hmac_sha256_signature,
)


class _WebhookBridgeDetector:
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
                confidence=0.96,
                class_id=0,
            )
        ]


class _WebhookBridgeRecognizer:
    def __init__(self, text: str) -> None:
        self._text = text

    def recognize(
        self,
        crop_pixels: Sequence[Sequence[int]],
        *,
        use_beam_search: bool = False,
    ) -> DecodedPlate:
        _ = (crop_pixels, use_beam_search)
        return DecodedPlate(text=self._text, confidence=0.95, token_indices=(1,))


def test_serving_watchlist_hits_dispatch_webhooks_and_expose_telemetry() -> None:
    secret = "bridge-signing-secret"
    transport = InMemoryWebhookTransport(status_codes=(200, 200, 200, 502, 200))
    dispatcher = WebhookAlertDispatcher(
        "https://alerts.local/hook",
        secret,
        transport=transport,
        max_retries=0,
    )
    watchlist = WatchlistMatcher(
        entries=[
            WatchlistEntry(
                plate_text="34HIT001",
                country_code="TR",
                category=WatchlistCategory.STOLEN,
                note="Priority vehicle",
            )
        ],
        max_edit_distance=0,
    )
    app = create_app(
        config=ServingConfig(),
        pipeline=PlateVisionPipeline(
            detector=_WebhookBridgeDetector(),
            recognizer=_WebhookBridgeRecognizer("34HIT001"),
        ),
        watchlist=watchlist,
        webhook_dispatcher=dispatcher,
    )
    client = AsgiTestClient(app)

    png_bytes = encode_grayscale_png([[132 for _ in range(120)] for _ in range(48)])
    b64_png = base64.b64encode(png_bytes).decode("ascii")

    predict_resp = client.post(
        "/v1/predict",
        json={"image_base64": b64_png, "mime_type": "image/png", "country_code": "TR"},
    )
    assert predict_resp.status_code == 200

    upload_resp = client.post(
        "/v1/predict/upload",
        raw_body=png_bytes,
        content_type="image/png",
    )
    assert upload_resp.status_code == 200

    batch_resp = client.post(
        "/v1/predict/batch",
        json={"items": [{"image_base64": b64_png, "mime_type": "image/png"}]},
    )
    assert batch_resp.status_code == 200

    redact_resp = client.post(
        "/v1/privacy/redact",
        json={"image_base64": b64_png, "mime_type": "image/png", "country_code": "TR"},
    )
    assert redact_resp.status_code == 200

    deliveries_resp = client.get("/v1/webhooks/deliveries?limit=10")
    assert deliveries_resp.status_code == 200
    deliveries_data = deliveries_resp.json()
    assert deliveries_data["total_dispatched"] == 4
    assert deliveries_data["delivered_count"] == 3
    assert deliveries_data["dead_letter_count"] == 1

    _, raw_body, req_headers = transport.sent_requests[0]
    assert verify_hmac_sha256_signature(
        secret,
        raw_body,
        req_headers["X-PlateVision-Signature"],
    )
    parsed = json.loads(raw_body.decode("utf-8"))
    assert parsed["plate_text"] == "34HIT001"
    assert parsed["payload"]["route"] == "/v1/predict"

    replay_resp = client.post("/v1/webhooks/replay", json={})
    assert replay_resp.status_code == 200
    assert replay_resp.json()["replayed_count"] == 1
    assert replay_resp.json()["succeeded_count"] == 1
    assert replay_resp.json()["remaining_dead_letters"] == 0

    test_resp = client.post(
        "/v1/webhooks/test",
        json={"plate_text": "06TST006", "country_code": "TR", "note": "smoke"},
    )
    assert test_resp.status_code == 200
    assert test_resp.json()["delivered"] is True

    bad_limit = client.get("/v1/webhooks/deliveries?limit=0")
    assert bad_limit.status_code == 422


def test_serving_webhook_endpoints_without_configured_dispatcher() -> None:
    app = create_app(
        config=ServingConfig(),
        pipeline=PlateVisionPipeline(
            detector=_WebhookBridgeDetector(),
            recognizer=_WebhookBridgeRecognizer("34CLR999"),
        ),
    )
    client = AsgiTestClient(app)

    png_bytes = encode_grayscale_png([[132 for _ in range(120)] for _ in range(48)])
    b64_png = base64.b64encode(png_bytes).decode("ascii")
    assert (
        client.post(
            "/v1/predict",
            json={"image_base64": b64_png, "mime_type": "image/png"},
        ).status_code
        == 200
    )

    empty_deliveries = client.get("/v1/webhooks/deliveries")
    assert empty_deliveries.status_code == 200
    assert empty_deliveries.json()["count"] == 0
    assert empty_deliveries.json()["total_dispatched"] == 0

    test_err = client.post("/v1/webhooks/test", json={})
    assert test_err.status_code == 503
    assert test_err.json()["error_code"] == "MODEL_LOAD_ERROR"

    replay_err = client.post("/v1/webhooks/replay", json={})
    assert replay_err.status_code == 503
    assert replay_err.json()["error_code"] == "MODEL_LOAD_ERROR"
