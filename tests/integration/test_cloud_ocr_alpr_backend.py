import base64
import json
from typing import Any

import pytest

from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline.cloud_api_backend import CloudApiAlprPipeline, CloudApiConfig
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.utils.exceptions import ModelLoadError


def test_cloud_api_alpr_providers_plate_recognizer_ocr_space_and_generic() -> None:
    png_bytes = encode_grayscale_png([[120 for _ in range(160)] for _ in range(80)])

    pr_pipeline = CloudApiAlprPipeline(
        CloudApiConfig(provider="plate_recognizer", api_key="pr-secret"),
        transport=lambda _u, _h, _b, _t: (
            200,
            json.dumps(
                {
                    "results": [
                        {
                            "plate": "34abc123",
                            "score": 0.94,
                            "box": {"xmin": 12, "ymin": 14, "xmax": 110, "ymax": 44},
                        }
                    ]
                }
            ).encode("utf-8"),
        ),
    )
    res_pr = pr_pipeline.predict_bytes(png_bytes, country_code="TR")
    assert res_pr.image_width == 160
    assert res_pr.image_height == 80
    assert len(res_pr.plates) == 1
    assert res_pr.plates[0].plate_text == "34ABC123"
    assert res_pr.plates[0].is_valid_format is True

    ocr_space_pipeline = CloudApiAlprPipeline(
        CloudApiConfig(provider="ocr_space", api_key="ocr-secret"),
        transport=lambda _u, _h, _b, _t: (
            200,
            json.dumps({"ParsedResults": [{"ParsedText": "Plate:\n06 XYZ 999\nOK"}]}).encode(
                "utf-8"
            ),
        ),
    )
    res_ocr = ocr_space_pipeline.predict_bytes(png_bytes, country_code="TR")
    assert len(res_ocr.plates) >= 1
    assert res_ocr.plates[0].plate_text == "06XYZ999"

    generic_pipeline = CloudApiAlprPipeline(
        CloudApiConfig(
            provider="generic",
            endpoint_url="https://ocr.internal.local/predict",
            api_key="gen-secret",
        ),
        transport=lambda _u, _h, _b, _t: (
            200,
            json.dumps({"plates": [{"plate_text": "35IZM45", "confidence": 0.91}]}).encode("utf-8"),
        ),
    )
    res_gen = generic_pipeline.predict_bytes(png_bytes, country_code="TR")
    assert res_gen.plates[0].plate_text == "35IZM45"

    err_pipeline = CloudApiAlprPipeline(
        CloudApiConfig(provider="plate_recognizer", api_key="pr-secret"),
        transport=lambda _u, _h, _b, _t: (502, b"Bad Gateway"),
    )
    with pytest.raises(ModelLoadError, match="502"):
        err_pipeline.predict_bytes(png_bytes)


def test_cloud_api_backend_auto_select_and_readyz(monkeypatch: Any) -> None:
    monkeypatch.setenv("PLATE_VISION_CLOUD_OCR_PROVIDER", "plate_recognizer")
    monkeypatch.setenv("PLATE_VISION_CLOUD_OCR_API_KEY", "test-cloud-token")

    client = AsgiTestClient(create_app())
    ready_resp = client.get("/readyz")
    assert ready_resp.status_code == 200
    assert ready_resp.json()["ready"] is True

    info_resp = client.get("/v1/info")
    assert info_resp.status_code == 200
    assert info_resp.json()["inference_backend"] == "cloud_api"

    # Without API key on explicit cloud_api, readyz returns 503
    monkeypatch.delenv("PLATE_VISION_CLOUD_OCR_API_KEY", raising=False)
    monkeypatch.setenv("PLATE_VISION_INFERENCE_BACKEND", "cloud_api")
    unready_client = AsgiTestClient(create_app())
    assert unready_client.get("/readyz").status_code == 503

    png_bytes = encode_grayscale_png([[100 for _ in range(120)] for _ in range(60)])
    # Also confirm injected CloudApiAlprPipeline works end-to-end on /v1/predict
    injected = CloudApiAlprPipeline(
        CloudApiConfig(provider="plate_recognizer", api_key="ok"),
        transport=lambda _u, _h, _b, _t: (
            200,
            json.dumps(
                {
                    "results": [
                        {
                            "plate": "34TST01",
                            "score": 0.92,
                            "box": {"xmin": 5, "ymin": 5, "xmax": 100, "ymax": 40},
                        }
                    ]
                }
            ).encode("utf-8"),
        ),
    )
    app_pred = AsgiTestClient(create_app(pipeline=injected))
    pred = app_pred.post(
        "/v1/predict",
        json={
            "image_base64": base64.b64encode(png_bytes).decode("ascii"),
            "mime_type": "image/png",
        },
    )
    assert pred.status_code == 200
    assert pred.json()["plates"][0]["plate_text"] == "34TST01"
