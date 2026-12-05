import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app


def test_serving_cors_preflight_headers_and_client_ip_allowlist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cfg = ServingConfig(
        api_keys=("secret-key",),
        cors_allowed_origins=("https://scanner.example.com",),
        allowed_client_ips=("10.20.30.40",),
    )
    client = AsgiTestClient(create_app(config=cfg))

    preflight_ok = client.request(
        "OPTIONS",
        "/v1/info",
        headers={"origin": "https://scanner.example.com"},
        client_host="10.20.30.40",
    )
    assert preflight_ok.status_code == 204
    assert preflight_ok.headers["access-control-allow-origin"] == "https://scanner.example.com"
    assert preflight_ok.headers["vary"] == "Origin"
    assert "DELETE" in preflight_ok.headers["access-control-allow-methods"]
    assert "x-api-key" in preflight_ok.headers["access-control-allow-headers"]

    blocked = client.request(
        "GET",
        "/v1/info",
        headers={"x-api-key": "secret-key", "origin": "https://scanner.example.com"},
        client_host="192.168.1.99",
    )
    assert blocked.status_code == 403
    assert blocked.json()["error_code"] == "FORBIDDEN"
    assert blocked.headers["access-control-allow-origin"] == "https://scanner.example.com"

    health_ok = client.request("GET", "/healthz", client_host="192.168.1.99")
    assert health_ok.status_code == 200

    allowed_ok = client.request(
        "GET",
        "/v1/info",
        headers={"x-api-key": "secret-key", "origin": "https://scanner.example.com"},
        client_host="10.20.30.40",
    )
    assert allowed_ok.status_code == 200
    assert allowed_ok.headers["access-control-allow-origin"] == "https://scanner.example.com"

    disallowed_origin = client.request(
        "GET",
        "/v1/info",
        headers={"x-api-key": "secret-key", "origin": "https://other.example.com"},
        client_host="10.20.30.40",
    )
    assert disallowed_origin.status_code == 200
    assert "access-control-allow-origin" not in disallowed_origin.headers

    monkeypatch.setenv("PLATE_VISION_CORS_ORIGINS", "*")
    monkeypatch.setenv("PLATE_VISION_ALLOWED_CLIENT_IPS", "127.0.0.1, 10.0.0.2")
    env_client = AsgiTestClient(create_app())
    env_ok = env_client.request(
        "GET",
        "/v1/info",
        headers={"origin": "https://any.example.com"},
        client_host="10.0.0.2",
    )
    assert env_ok.status_code == 200
    assert env_ok.headers["access-control-allow-origin"] == "*"
    assert "vary" not in env_ok.headers

    env_blocked = env_client.request("GET", "/v1/info", client_host="10.0.0.3")
    assert env_blocked.status_code == 403
