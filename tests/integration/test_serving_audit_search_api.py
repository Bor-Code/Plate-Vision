import base64
from collections.abc import Sequence
from pathlib import Path

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.detection.models import DetectionPrediction
from plate_vision.pipeline.runner import PlateVisionPipeline
from plate_vision.recognition.decoding import DecodedPlate
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.utils.storage import PredictionAuditRecord, SqlitePredictionStore


class _DetectorForAuditSearch:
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


class _RecognizerForAuditSearch:
    def __init__(self, text: str) -> None:
        self._text = text

    def recognize(
        self,
        crop_pixels: Sequence[Sequence[int]],
        *,
        use_beam_search: bool = False,
    ) -> DecodedPlate:
        _ = (crop_pixels, use_beam_search)
        return DecodedPlate(text=self._text, confidence=0.93, token_indices=(1,))


class _MinimalProtocolStore:
    def __init__(self, records: list[PredictionAuditRecord]) -> None:
        self._records = records

    def save(self, record: PredictionAuditRecord) -> None:
        self._records.append(record)

    def list_records(self, limit: int | None = None) -> tuple[PredictionAuditRecord, ...]:
        if limit is None:
            return tuple(self._records)
        return tuple(self._records[-limit:])


def test_serving_sqlite_config_persists_across_restarts_and_supports_search_summary(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "persistent_audit.db"
    png_bytes = encode_grayscale_png([[128 for _ in range(120)] for _ in range(48)])
    b64_png = base64.b64encode(png_bytes).decode("ascii")

    app_first = create_app(
        config=ServingConfig(audit_sqlite_path=db_path),
        pipeline=PlateVisionPipeline(
            detector=_DetectorForAuditSearch(),
            recognizer=_RecognizerForAuditSearch("34ANK101"),
        ),
    )
    client_first = AsgiTestClient(app_first)
    resp1 = client_first.post(
        "/v1/predict",
        json={"image_base64": b64_png, "mime_type": "image/png", "country_code": "TR"},
    )
    assert resp1.status_code == 200

    app_second = create_app(
        config=ServingConfig(audit_sqlite_path=db_path),
        pipeline=PlateVisionPipeline(
            detector=_DetectorForAuditSearch(),
            recognizer=_RecognizerForAuditSearch("06IST202"),
        ),
    )
    client_second = AsgiTestClient(app_second)
    resp2 = client_second.post(
        "/v1/predict",
        json={"image_base64": b64_png, "mime_type": "image/png", "country_code": "TR"},
    )
    assert resp2.status_code == 200

    search_resp = client_second.get("/v1/audit/search?plate=ank&country_code=tr&limit=10")
    assert search_resp.status_code == 200
    assert search_resp.json()["count"] == 1
    assert search_resp.json()["records"][0]["plate_texts"] == ["34ANK101"]

    summary_resp = client_second.get("/v1/audit/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["total_records"] == 2
    assert summary["unique_plates"] == 2
    assert summary["country_counts"] == {"TR": 2}

    bad_limit = client_second.get("/v1/audit/search?plate=34&limit=0")
    assert bad_limit.status_code == 422

    metrics_text = client_second.get("/metrics").text
    assert 'route="/v1/audit/search",status="200"' in metrics_text
    assert 'route="/v1/audit/summary",status="200"' in metrics_text


def test_create_app_env_sqlite_path_and_protocol_store_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "env_audit.db"
    monkeypatch.setenv("PLATE_VISION_AUDIT_SQLITE_PATH", str(db_path))

    png_bytes = encode_grayscale_png([[128 for _ in range(120)] for _ in range(48)])
    b64_png = base64.b64encode(png_bytes).decode("ascii")

    app = create_app(
        pipeline=PlateVisionPipeline(
            detector=_DetectorForAuditSearch(),
            recognizer=_RecognizerForAuditSearch("35IZM350"),
        )
    )
    client = AsgiTestClient(app)
    resp = client.post(
        "/v1/predict",
        json={"image_base64": b64_png, "mime_type": "image/png"},
    )
    assert resp.status_code == 200

    store = SqlitePredictionStore(db_path)
    assert store.count() == 1

    custom_store = _MinimalProtocolStore([])
    custom_app = create_app(
        config=ServingConfig(),
        pipeline=PlateVisionPipeline(
            detector=_DetectorForAuditSearch(),
            recognizer=_RecognizerForAuditSearch("16BRS160"),
        ),
        storage=custom_store,
    )
    custom_client = AsgiTestClient(custom_app)
    custom_client.post(
        "/v1/predict",
        json={"image_base64": b64_png, "mime_type": "image/png"},
    )
    fallback_search = custom_client.get("/v1/audit/search?plate=BRS")
    assert fallback_search.status_code == 200
    assert fallback_search.json()["count"] == 1
