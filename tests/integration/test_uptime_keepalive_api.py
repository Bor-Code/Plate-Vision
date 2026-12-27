from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.uptime import UptimeMonitor, format_uptime_human


def _login_headers(client: AsgiTestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_format_uptime_human_and_db_failure_fallback() -> None:
    assert format_uptime_human(45) == "0m 45s"
    assert format_uptime_human(3665) == "1h 1m 05s"
    assert format_uptime_human(90061) == "1d 1h 1m 01s"

    monitor = UptimeMonitor()
    closed_engine = DatabaseEngine("sqlite:///:memory:")
    closed_engine.close()
    snap = monitor.snapshot(closed_engine, stale_threshold_seconds=60.0)
    assert snap.db_ok is False
    assert snap.keepalive_healthy is True
    assert snap.total_pings == 0


def test_uptime_keepalive_endpoints_and_rbac() -> None:
    cfg = ServingConfig(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
    )
    client = AsgiTestClient(create_app(config=cfg))
    admin_hdr = _login_headers(client, "admin", "admin-password")
    op_hdr = _login_headers(client, "operator", "operator-password")

    assert client.get("/ping", headers={"X-Keepalive-Source": "github-actions"}).status_code == 200
    assert client.request("HEAD", "/ping").status_code == 200
    assert client.get("/healthz").status_code == 200

    assert client.get("/v1/admin/uptime/status", headers=op_hdr).status_code == 403
    assert client.post("/v1/admin/uptime/probe", headers=op_hdr).status_code == 403

    status_resp = client.get("/v1/admin/uptime/status", headers=admin_hdr)
    assert status_resp.status_code == 200
    data = status_resp.json()
    assert data["total_pings"] >= 3
    assert data["keepalive_healthy"] is True
    assert data["db_ok"] is True
    assert data["db_dialect"] == "sqlite"
    sources = [item["source"] for item in data["recent_heartbeats"]]
    assert "github-actions" in sources
    assert "healthcheck" in sources

    probe_resp = client.post("/v1/admin/uptime/probe", headers=admin_hdr)
    assert probe_resp.status_code == 200
    probe_data = probe_resp.json()
    assert probe_data["total_pings"] == data["total_pings"] + 1
    assert probe_data["recent_heartbeats"][0]["source"] == "manual_probe"
