from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from plate_vision.config.schema import ServingConfig
from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline.fast_alpr_backend import (
    DEFAULT_FAST_ALPR_VIDEO_DETECTOR_MODEL,
    FastAlprConfig,
    FastAlprPipeline,
)
from plate_vision.pipeline.runner import PipelineInferenceResult, PlatePredictionResult
from plate_vision.serving.app import create_app
from plate_vision.utils.storage import (
    InMemoryPredictionStore,
    PredictionCache,
    PredictionStorageProtocol,
)


class _FakeBgrImage:
    shape = (120, 320, 3)


class _MixedVideoFrameEngine:
    def predict(self, image: object) -> list[SimpleNamespace]:
        _ = image
        return [
            SimpleNamespace(
                detection=SimpleNamespace(
                    bounding_box=SimpleNamespace(x1=80.0, y1=40.0, x2=200.0, y2=72.0),
                    confidence=0.90,
                ),
                ocr=SimpleNamespace(text="34JV1180", confidence=0.95),
            ),
            SimpleNamespace(
                detection=SimpleNamespace(
                    bounding_box=SimpleNamespace(x1=0.0, y1=50.0, x2=45.0, y2=70.0),
                    confidence=0.85,
                ),
                ocr=SimpleNamespace(text="37E", confidence=0.92),
            ),
            SimpleNamespace(
                detection=SimpleNamespace(
                    bounding_box=SimpleNamespace(x1=220.0, y1=45.0, x2=240.0, y2=58.0),
                    confidence=0.88,
                ),
                ocr=SimpleNamespace(text="34DB3368", confidence=0.91),
            ),
            SimpleNamespace(
                detection=SimpleNamespace(
                    bounding_box=SimpleNamespace(x1=120.0, y1=80.0, x2=210.0, y2=102.0),
                    confidence=0.30,
                ),
                ocr=SimpleNamespace(text="34LZ5675", confidence=0.95),
            ),
        ]


class _StaticMixedPipeline:
    country_code = "TR"
    cache: PredictionCache[PipelineInferenceResult] | None = None
    storage: PredictionStorageProtocol | None = None

    def predict_bytes(self, image_bytes: bytes) -> PipelineInferenceResult:
        _ = image_bytes
        return PipelineInferenceResult(
            plates=(
                PlatePredictionResult(
                    bbox=BoundingBox(x_min=60.0, y_min=30.0, x_max=180.0, y_max=62.0),
                    detection_confidence=0.91,
                    recognition_confidence=0.92,
                    combined_confidence=0.84,
                    raw_text="06ANK001",
                    plate_text="06ANK001",
                    country_code="TR",
                    is_valid_format=True,
                    was_corrected=False,
                ),
                PlatePredictionResult(
                    bbox=BoundingBox(x_min=10.0, y_min=20.0, x_max=60.0, y_max=40.0),
                    detection_confidence=0.85,
                    recognition_confidence=0.90,
                    combined_confidence=0.76,
                    raw_text="37E",
                    plate_text="37E",
                    country_code="TR",
                    is_valid_format=False,
                    was_corrected=False,
                ),
                PlatePredictionResult(
                    bbox=BoundingBox(x_min=80.0, y_min=70.0, x_max=170.0, y_max=96.0),
                    detection_confidence=0.80,
                    recognition_confidence=0.40,
                    combined_confidence=0.32,
                    raw_text="34LOW999",
                    plate_text="34LOW999",
                    country_code="TR",
                    is_valid_format=True,
                    was_corrected=False,
                ),
            ),
            image_width=320,
            image_height=120,
            latency_ms=4.5,
        )


def test_predict_video_frame_filters_noise_propagates_country_and_skips_audit() -> None:
    pipeline = FastAlprPipeline(
        config=FastAlprConfig(country_code="TR"),
        alpr_engine=_MixedVideoFrameEngine(),
        image_decoder=lambda _raw: _FakeBgrImage(),
    )
    store = InMemoryPredictionStore()
    app = create_app(
        config=ServingConfig(max_payload_bytes=65536),
        pipeline=pipeline,
        storage=store,
    )
    client = TestClient(app)

    raw_png = encode_grayscale_png([[128 for _ in range(320)] for _ in range(120)])
    resp = client.post(
        "/v1/predict/frame?country_code=TR&min_confidence=0.45"
        "&min_detector_confidence=0.38&min_plate_width=28&min_plate_height=10&min_plate_length=5",
        content=raw_png,
        headers={"Content-Type": "image/png"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["plates"]) == 1
    assert data["plates"][0]["plate_text"] == "34JV1180"
    assert data["plates"][0]["country_code"] == "TR"
    assert store.list_records() == ()


def test_predict_video_frame_rejects_short_invalid_and_empty_payload() -> None:
    app = create_app(
        config=ServingConfig(max_payload_bytes=2048),
        pipeline=_StaticMixedPipeline(),
    )
    client = TestClient(app)

    empty_resp = client.post(
        "/v1/predict/frame",
        content=b"",
        headers={"Content-Type": "image/jpeg"},
    )
    assert empty_resp.status_code == 422

    for qs in (
        "min_confidence=1.5",
        "min_detector_confidence=-0.1",
        "min_plate_width=-1",
        "min_plate_length=0",
    ):
        bad_param_resp = client.post(
            f"/v1/predict/frame?{qs}",
            content=b"abc",
            headers={"Content-Type": "image/jpeg"},
        )
        assert bad_param_resp.status_code == 422

    too_big_resp = client.post(
        "/v1/predict/frame",
        content=b"x" * 2049,
        headers={"Content-Type": "image/jpeg"},
    )
    assert too_big_resp.status_code == 422

    raw_png = encode_grayscale_png([[120 for _ in range(320)] for _ in range(120)])
    ok_resp = client.post(
        "/v1/predict/frame?fast_mode=false",
        content=raw_png,
        headers={"Content-Type": "image/png"},
    )
    assert ok_resp.status_code == 200
    plates = ok_resp.json()["plates"]
    assert len(plates) == 1
    assert plates[0]["plate_text"] == "06ANK001"


def test_predict_video_frame_fast_mode_and_rate_limit_rpm_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created_detectors: list[str | None] = []

    class _MockFastPipe(FastAlprPipeline):
        def __init__(
            self,
            *,
            config: FastAlprConfig | None = None,
            max_payload_bytes: int = 10_485_760,
            timeout_seconds: float = 15.0,
        ) -> None:
            assert config is not None
            created_detectors.append(config.detector_model)
            super().__init__(
                config=config,
                max_payload_bytes=max_payload_bytes,
                timeout_seconds=timeout_seconds,
                alpr_engine=_MixedVideoFrameEngine(),
                image_decoder=lambda _raw: _FakeBgrImage(),
            )

    monkeypatch.setenv("PLATE_VISION_INFERENCE_BACKEND", "fast_alpr")
    monkeypatch.setenv("PLATE_VISION_RATE_LIMIT_RPM", "3600")
    monkeypatch.setattr("plate_vision.serving.app.FastAlprPipeline", _MockFastPipe)

    app = create_app()
    client = TestClient(app)
    raw_png = encode_grayscale_png([[128 for _ in range(320)] for _ in range(120)])

    fast_resp = client.post(
        "/v1/predict/frame?fast_mode=true&country_code=TR",
        content=raw_png,
        headers={"Content-Type": "image/png"},
    )
    assert fast_resp.status_code == 200
    assert fast_resp.headers["x-ratelimit-remaining"] == "3599"
    assert created_detectors == [DEFAULT_FAST_ALPR_VIDEO_DETECTOR_MODEL]

    hq_resp = client.post(
        "/v1/predict/frame?fast_mode=false&country_code=TR",
        content=raw_png,
        headers={"Content-Type": "image/png"},
    )
    assert hq_resp.status_code == 200
    assert created_detectors[-1] == "yolo-v9-s-608-license-plate-end2end"


def test_create_app_defaults_to_3600_rpm_when_env_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PLATE_VISION_RATE_LIMIT_RPM", raising=False)
    app = create_app(pipeline=_StaticMixedPipeline())
    client = TestClient(app)
    raw_png = encode_grayscale_png([[128 for _ in range(320)] for _ in range(120)])
    resp = client.post(
        "/v1/predict/frame",
        content=raw_png,
        headers={"Content-Type": "image/png"},
    )
    assert resp.status_code == 200
    assert resp.headers["x-ratelimit-remaining"] == "3599"
