from pathlib import Path

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.pipeline.fast_alpr_backend import is_fast_alpr_available
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.utils.storage import (
    LocalJsonlPredictionStore,
    PredictionAuditRecord,
)


class _CustomMemoryStore:
    def save(self, record: PredictionAuditRecord) -> None:
        _ = record

    def list_records(self, limit: int | None = None) -> tuple[PredictionAuditRecord, ...]:
        _ = limit
        return ()


def test_serving_country_autodetect_and_service_info_variants(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "info_audit.db"
    wl_path = tmp_path / "info_watchlist.json"
    app = create_app(
        config=ServingConfig(
            inference_backend="fast_alpr",
            audit_sqlite_path=db_path,
            watchlist_json_path=wl_path,
            webhook_endpoint_url="https://hooks.internal/alerts",
            webhook_signing_secret="top-secret-signing-key",
            api_keys=("secret-api-key-1",),
        )
    )
    client = AsgiTestClient(app)
    auth_headers = {"x-api-key": "secret-api-key-1"}

    info_resp = client.get("/v1/info", headers=auth_headers)
    assert info_resp.status_code == 200
    info = info_resp.json()
    assert info["inference_backend"] == "fast_alpr"
    assert info["audit_storage_backend"] == "sqlite"
    assert info["watchlist_persistent"] is True
    assert info["webhook_configured"] is True
    assert info["registered_countries_count"] >= 28
    assert "top-secret-signing-key" not in info_resp.text
    assert "secret-api-key-1" not in info_resp.text

    detect_gb = client.post(
        "/v1/profiles/detect",
        json={"plate_text": "AB12CDE"},
        headers=auth_headers,
    )
    assert detect_gb.status_code == 200
    assert detect_gb.json()["country_code"] == "GB"
    assert detect_gb.json()["is_valid_format"] is True

    detect_de = client.post(
        "/v1/profiles/detect",
        json={"plate_text": "MAB1234", "candidate_countries": ["TR", "DE"]},
        headers=auth_headers,
    )
    assert detect_de.status_code == 200
    assert detect_de.json()["country_code"] == "DE"
    assert detect_de.json()["is_valid_format"] is True

    bad_candidates = client.post(
        "/v1/profiles/detect",
        json={"plate_text": "34ABC123", "candidate_countries": []},
        headers=auth_headers,
    )
    assert bad_candidates.status_code == 422

    unknown_candidate = client.post(
        "/v1/profiles/detect",
        json={"plate_text": "34ABC123", "candidate_countries": ["ZZ"]},
        headers=auth_headers,
    )
    assert unknown_candidate.status_code == 422

    metrics_text = client.get("/metrics", headers=auth_headers).text
    assert 'route="/v1/info",status="200"' in metrics_text
    assert 'route="/v1/profiles/detect",status="200"' in metrics_text

    jsonl_client = AsgiTestClient(
        create_app(storage=LocalJsonlPredictionStore(tmp_path / "audit.jsonl"))
    )
    assert jsonl_client.get("/v1/info").json()["audit_storage_backend"] == "jsonl"

    custom_client = AsgiTestClient(create_app(storage=_CustomMemoryStore()))
    assert custom_client.get("/v1/info").json()["audit_storage_backend"] == "custom"

    default_client = AsgiTestClient(create_app())
    default_info = default_client.get("/v1/info").json()
    assert default_info["audit_storage_backend"] == "memory"
    expected_default_backend = "fast_alpr" if is_fast_alpr_available() else "onnx"
    assert default_info["inference_backend"] == expected_default_backend

    monkeypatch.setenv("PLATE_VISION_INFERENCE_BACKEND", "onnx")
    explicit_onnx_client = AsgiTestClient(create_app())
    assert explicit_onnx_client.get("/v1/info").json()["inference_backend"] == "onnx"
