import json

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.pipeline.cloud_api_backend import CloudApiAlprPipeline, CloudApiConfig
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.utils.exceptions import ModelLoadError


def _login_headers(client: AsgiTestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_cloud_api_pipeline_stats_and_test_connection() -> None:
    calls: list[str] = []

    def ok_transport(
        url: str, _headers: dict[str, str], _body: bytes, _timeout: float
    ) -> tuple[int, bytes]:
        calls.append(url)
        return 200, json.dumps({"results": [{"plate": "34ABC123", "score": 0.95}]}).encode("utf-8")

    pipe = CloudApiAlprPipeline(
        config=CloudApiConfig(provider="plate_recognizer", api_key="secret-tok"),
        transport=ok_transport,
    )
    res = pipe.predict_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 20)
    assert len(res.plates) == 1
    probe = pipe.test_connection()
    assert probe.ok is True
    assert probe.status_code == 200
    assert probe.plates_detected == 1
    stats = pipe.get_stats()
    assert stats.total_requests == 2
    assert stats.successful_requests == 2
    assert stats.failed_requests == 0
    assert stats.total_plates_detected == 2
    assert stats.has_api_key is True
    assert stats.last_status_code == 200
    assert stats.last_error is None
    assert len(calls) == 2

    def http_err_transport(
        _url: str, _headers: dict[str, str], _body: bytes, _timeout: float
    ) -> tuple[int, bytes]:
        return 401, b'{"detail":"invalid token"}'

    err_pipe = CloudApiAlprPipeline(
        config=CloudApiConfig(provider="plate_recognizer", api_key="bad-tok"),
        transport=http_err_transport,
    )
    with pytest.raises(ModelLoadError):
        err_pipe.predict_bytes(b"img")
    probe_err = err_pipe.test_connection()
    assert probe_err.ok is False
    assert probe_err.status_code == 401
    assert err_pipe.get_stats().failed_requests == 2

    def bad_json_transport(
        _url: str, _headers: dict[str, str], _body: bytes, _timeout: float
    ) -> tuple[int, bytes]:
        return 200, b"not-json"

    json_err_pipe = CloudApiAlprPipeline(
        config=CloudApiConfig(provider="plate_recognizer", api_key="ok"),
        transport=bad_json_transport,
    )
    with pytest.raises(ModelLoadError):
        json_err_pipe.predict_bytes(b"img")
    probe_bad_json = json_err_pipe.test_connection()
    assert probe_bad_json.ok is False
    assert "Invalid JSON" in probe_bad_json.detail

    def exc_transport(
        _url: str, _headers: dict[str, str], _body: bytes, _timeout: float
    ) -> tuple[int, bytes]:
        raise ModelLoadError("network unreachable")

    generic_missing = CloudApiAlprPipeline(
        config=CloudApiConfig(provider="generic"),
        transport=exc_transport,
    )
    assert generic_missing.get_stats().endpoint_url == ""
    probe_missing = generic_missing.test_connection()
    assert probe_missing.ok is False
    assert probe_missing.status_code is None
    with pytest.raises(ModelLoadError):
        generic_missing.predict_bytes(b"img")


def test_cloud_ocr_admin_endpoints_and_rbac() -> None:
    def fake_transport(
        _url: str, _headers: dict[str, str], _body: bytes, _timeout: float
    ) -> tuple[int, bytes]:
        return 200, json.dumps({"results": [{"plate": "06ANK06", "score": 0.91}]}).encode("utf-8")

    cfg = ServingConfig(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
        inference_backend="cloud_api",
        cloud_ocr_provider="plate_recognizer",
        cloud_ocr_api_key="initial-secret",
    )
    pipe = CloudApiAlprPipeline(
        config=CloudApiConfig(
            provider="plate_recognizer",
            api_key="initial-secret",
        ),
        transport=fake_transport,
    )
    client = AsgiTestClient(create_app(config=cfg, pipeline=pipe))
    admin_hdr = _login_headers(client, "admin", "admin-password")
    op_hdr = _login_headers(client, "operator", "operator-password")

    assert client.get("/v1/admin/cloud-ocr/status", headers=op_hdr).status_code == 403
    assert client.post("/v1/admin/cloud-ocr/test", headers=op_hdr).status_code == 403

    status_resp = client.get("/v1/admin/cloud-ocr/status", headers=admin_hdr)
    assert status_resp.status_code == 200
    body = status_resp.json()
    assert body["cloud_active"] is True
    assert body["has_api_key"] is True
    assert body["provider"] == "plate_recognizer"

    test_resp = client.post("/v1/admin/cloud-ocr/test", headers=admin_hdr)
    assert test_resp.status_code == 200
    assert test_resp.json()["result"]["ok"] is True
    assert test_resp.json()["result"]["plates_detected"] == 1

    # Update provider and endpoint without clearing existing API key
    cfg_resp = client.post(
        "/v1/admin/cloud-ocr/config",
        headers=admin_hdr,
        json={
            "provider": "ocr_space",
            "endpoint_url": "https://api.ocr.space/parse/image",
            "api_key": "",
            "activate_backend": True,
        },
    )
    assert cfg_resp.status_code == 200
    updated = cfg_resp.json()
    assert updated["provider"] == "ocr_space"
    assert updated["has_api_key"] is True
    assert updated["cloud_active"] is True
