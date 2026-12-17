import time
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from plate_vision.serving.app import create_app


def _login_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_lifespan_background_worker_drains_jobs_and_controls(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "auth.db"))
    monkeypatch.setenv("PLATE_VISION_ADMIN_USERNAME", "admin")
    monkeypatch.setenv("PLATE_VISION_ADMIN_PASSWORD", "admin-pass")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_USERNAME", "operator")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_PASSWORD", "operator-pass")
    monkeypatch.setenv("PLATE_VISION_WORKER_ENABLED", "true")
    monkeypatch.setenv("PLATE_VISION_WORKER_POLL_SECONDS", "0.05")
    monkeypatch.setenv("PLATE_VISION_WORKER_BATCH_LIMIT", "10")

    app = create_app()
    with TestClient(app) as client:
        admin_headers = _login_headers(client, "admin", "admin-pass")
        op_headers = _login_headers(client, "operator", "operator-pass")

        assert client.get("/v1/admin/worker/status", headers=op_headers).status_code == 403

        enqueue_resp = client.post(
            "/v1/admin/jobs",
            headers=admin_headers,
            json={"job_type": "audit_digest", "payload": {"auto": True}},
        )
        assert enqueue_resp.status_code == 200
        job_id = enqueue_resp.json()["job_id"]

        deadline = time.monotonic() + 2.5
        completed = False
        while time.monotonic() < deadline:
            jobs_resp = client.get("/v1/admin/jobs?limit=10", headers=admin_headers)
            assert jobs_resp.status_code == 200
            matched = [j for j in jobs_resp.json()["jobs"] if j["job_id"] == job_id]
            if matched and matched[0]["status"] == "completed":
                completed = True
                break
            time.sleep(0.05)
        assert completed is True

        status_resp = client.get("/v1/admin/worker/status", headers=admin_headers)
        assert status_resp.status_code == 200
        assert status_resp.json()["running"] is True
        assert status_resp.json()["jobs_processed_total"] >= 1

        paused = client.post(
            "/v1/admin/worker/toggle",
            headers=admin_headers,
            json={"enabled": False},
        )
        assert paused.status_code == 200
        assert paused.json()["enabled"] is False
        assert paused.json()["running"] is False

        resumed = client.post(
            "/v1/admin/worker/toggle",
            headers=admin_headers,
            json={"enabled": True},
        )
        assert resumed.status_code == 200
        assert resumed.json()["enabled"] is True

        triggered = client.post("/v1/admin/worker/trigger", headers=admin_headers)
        assert triggered.status_code == 200
        assert triggered.json()["cycles_completed"] >= 1


def test_reverse_proxy_security_headers_and_xff_rate_limit(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "auth.db"))
    monkeypatch.setenv("PLATE_VISION_OPERATOR_USERNAME", "operator")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_PASSWORD", "operator-pass")
    monkeypatch.setenv("PLATE_VISION_WORKER_ENABLED", "false")
    monkeypatch.setenv("PLATE_VISION_TRUST_PROXY_HEADERS", "true")
    monkeypatch.setenv("PLATE_VISION_RATE_LIMIT_RPM", "2")

    client = TestClient(create_app())
    op_headers = _login_headers(client, "operator", "operator-pass")

    https_resp = client.get(
        "/healthz",
        headers={"X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.10"},
    )
    assert https_resp.status_code == 200
    assert https_resp.headers["x-content-type-options"] == "nosniff"
    assert https_resp.headers["x-frame-options"] == "SAMEORIGIN"
    assert "max-age=31536000" in https_resp.headers["strict-transport-security"]

    assert (
        client.get(
            "/v1/sites", headers={**op_headers, "X-Forwarded-For": "198.51.100.1"}
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/v1/sites", headers={**op_headers, "X-Forwarded-For": "198.51.100.1"}
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/v1/sites", headers={**op_headers, "X-Forwarded-For": "198.51.100.1"}
        ).status_code
        == 429
    )
    assert (
        client.get(
            "/v1/sites", headers={**op_headers, "X-Forwarded-For": "198.51.100.2"}
        ).status_code
        == 200
    )


def test_caddy_reverse_proxy_and_prod_compose_config() -> None:
    caddyfile = Path("docker/Caddyfile")
    compose_path = Path("docker/docker-compose.prod.yml")
    env_example = Path("docker/.env.prod.example")

    caddy_text = caddyfile.read_text(encoding="utf-8")
    assert "reverse_proxy" in caddy_text
    assert "Strict-Transport-Security" in caddy_text
    assert "/v1/events/stream" in caddy_text
    assert "flush_interval -1" in caddy_text

    compose_text = compose_path.read_text(encoding="utf-8")
    assert "caddy:2-alpine" in compose_text
    assert "INSTALL_POSTGRES" in compose_text
    assert "PLATE_VISION_WORKER_ENABLED" in compose_text
    assert "PLATE_VISION_TRUST_PROXY_HEADERS" in compose_text

    env_text = env_example.read_text(encoding="utf-8")
    assert "PLATE_VISION_DOMAIN=" in env_text
    assert "PLATE_VISION_TRUST_PROXY_HEADERS=" in env_text
