import base64
from typing import TYPE_CHECKING

from plate_vision.config.schema import ServingConfig
from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline.runner import PipelineInferenceResult, PlatePredictionResult
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.utils.storage import PredictionCache, compute_payload_sha256

if TYPE_CHECKING:
    from plate_vision.utils.storage import PredictionStorageProtocol


class _CachedPipelineStub:
    def __init__(self, cache: PredictionCache[PipelineInferenceResult] | None) -> None:
        self.country_code = "TR"
        self.cache = cache
        self.storage: PredictionStorageProtocol | None = None

    def predict_bytes(self, image_bytes: bytes) -> PipelineInferenceResult:
        cache_key = compute_payload_sha256(image_bytes)
        if self.cache is not None:
            cached = self.cache.get(cache_key)
            if cached is not None:
                return cached
        result = PipelineInferenceResult(
            plates=(
                PlatePredictionResult(
                    bbox=BoundingBox(x_min=2.0, y_min=2.0, x_max=40.0, y_max=20.0),
                    raw_text="34SVS06",
                    plate_text="34SVS06",
                    country_code="TR",
                    detection_confidence=0.95,
                    recognition_confidence=0.97,
                    combined_confidence=0.9215,
                    is_valid_format=True,
                    was_corrected=False,
                ),
            ),
            image_width=64,
            image_height=32,
            latency_ms=3.5,
        )
        if self.cache is not None:
            self.cache.put(cache_key, result)
        return result


def test_serving_cache_management_and_metrics_summary_api() -> None:
    png_bytes = encode_grayscale_png([[128 for _ in range(64)] for _ in range(32)])
    b64 = base64.b64encode(png_bytes).decode("ascii")

    no_cache_client = AsgiTestClient(
        create_app(config=ServingConfig(), pipeline=_CachedPipelineStub(cache=None))
    )
    disabled_stats = no_cache_client.get("/v1/cache/stats")
    assert disabled_stats.status_code == 200
    assert disabled_stats.json()["enabled"] is False
    disabled_clear = no_cache_client.request("DELETE", "/v1/cache")
    assert disabled_clear.status_code == 200
    assert disabled_clear.json() == {"cleared_entries": 0, "cache_enabled": False}

    cache: PredictionCache[PipelineInferenceResult] = PredictionCache(max_entries=16)
    client = AsgiTestClient(
        create_app(config=ServingConfig(), pipeline=_CachedPipelineStub(cache=cache))
    )

    assert client.post("/v1/predict", json={"image_base64": b64}).status_code == 200
    assert client.post("/v1/predict", json={"image_base64": b64}).status_code == 200

    stats_resp = client.get("/v1/cache/stats")
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["enabled"] is True
    assert stats["size"] == 1
    assert stats["max_entries"] == 16
    assert stats["hits"] == 1
    assert stats["misses"] == 1
    assert stats["hit_rate"] == 0.5

    clear_resp = client.request("DELETE", "/v1/cache")
    assert clear_resp.status_code == 200
    assert clear_resp.json() == {"cleared_entries": 1, "cache_enabled": True}

    after_stats = client.get("/v1/cache/stats").json()
    assert after_stats["size"] == 0
    assert after_stats["hits"] == 0
    assert after_stats["misses"] == 0
    assert after_stats["hit_rate"] == 0.0

    summary_resp = client.get("/v1/metrics/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["requests_total"] >= 6
    assert summary["plates_detected_total"] >= 2
