import base64
from types import SimpleNamespace

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline import FastAlprConfig, FastAlprPipeline
from plate_vision.serving import AsgiTestClient, create_app


class _FakeBgr:
    def __init__(self, height: int, width: int) -> None:
        self.shape = (height, width, 3)


def test_serving_api_with_fast_alpr_pipeline() -> None:
    class _StubAlprEngine:
        def predict(self, image: object) -> list[object]:
            _ = image
            return [
                SimpleNamespace(
                    detection=SimpleNamespace(
                        confidence=0.91,
                        bounding_box=SimpleNamespace(x1=20.0, y1=12.0, x2=100.0, y2=36.0),
                    ),
                    ocr=SimpleNamespace(text="34SVS06", confidence=[0.95, 0.99]),
                )
            ]

    pipeline = FastAlprPipeline(
        config=FastAlprConfig(country_code="TR"),
        alpr_engine=_StubAlprEngine(),
        image_decoder=lambda _raw: _FakeBgr(48, 120),
    )
    app = create_app(
        config=ServingConfig(inference_backend="fast_alpr"),
        pipeline=pipeline,
    )
    client = AsgiTestClient(app)

    ready_resp = client.get("/readyz")
    assert ready_resp.status_code == 200
    assert ready_resp.json()["ready"] is True

    png_bytes = encode_grayscale_png([[140 for _ in range(120)] for _ in range(48)])
    b64_png = base64.b64encode(png_bytes).decode("ascii")

    predict_resp = client.post(
        "/v1/predict",
        json={"image_base64": b64_png, "mime_type": "image/png", "country_code": "TR"},
    )
    assert predict_resp.status_code == 200
    assert predict_resp.json()["plates"][0]["plate_text"] == "34SVS06"

    video_resp = client.post(
        "/v1/predict/video",
        json={
            "frames": [
                {"image_base64": b64_png, "mime_type": "image/png"},
                {"image_base64": b64_png, "mime_type": "image/png"},
            ],
            "fps": 10.0,
        },
    )
    assert video_resp.status_code == 200
    assert video_resp.json()["final_tracks"][0]["consensus_text"] == "34SVS06"

    audit_resp = client.get("/v1/audit/recent?limit=5")
    assert audit_resp.status_code == 200
    assert audit_resp.json()["count"] >= 1


def test_serving_fast_alpr_readiness_without_preloaded_pipeline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PLATE_VISION_INFERENCE_BACKEND", "fast_alpr")
    monkeypatch.setattr("plate_vision.serving.app.is_fast_alpr_available", lambda: False)
    app = create_app()
    client = AsgiTestClient(app)

    ready_resp = client.get("/readyz")
    assert ready_resp.status_code == 503
    assert ready_resp.json()["ready"] is False
