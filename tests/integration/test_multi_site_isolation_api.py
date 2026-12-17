from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.auth import is_admin_only_path


def _login_headers(client: AsgiTestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_multi_site_tenant_isolation_and_rbac_api(monkeypatch: Any, tmp_path: Path) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "auth.db"))
    monkeypatch.setenv("PLATE_VISION_ADMIN_USERNAME", "admin")
    monkeypatch.setenv("PLATE_VISION_ADMIN_PASSWORD", "admin-pass")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_USERNAME", "operator")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_PASSWORD", "operator-pass")

    assert is_admin_only_path("/v1/sites", "GET") is False
    assert is_admin_only_path("/v1/sites/default/summary", "GET") is False
    assert is_admin_only_path("/v1/sites", "POST") is True
    assert is_admin_only_path("/v1/sites/ankara-north", "DELETE") is True

    client = AsgiTestClient(create_app())
    admin_headers = _login_headers(client, "admin", "admin-pass")
    op_headers = _login_headers(client, "operator", "operator-pass")

    initial_sites = client.get("/v1/sites", headers=op_headers)
    assert initial_sites.status_code == 200
    assert [s["site_id"] for s in initial_sites.json()["sites"]] == ["default"]

    # Operator cannot mutate sites.
    op_create = client.post(
        "/v1/sites",
        headers=op_headers,
        json={"site_id": "ankara-north", "name": "Ankara North", "capacity": 120},
    )
    assert op_create.status_code == 403

    created = client.post(
        "/v1/sites",
        headers=admin_headers,
        json={
            "site_id": "ankara-north",
            "name": "Ankara North",
            "address": "Cankaya",
            "capacity": 120,
        },
    )
    assert created.status_code == 200
    assert created.json()["site_id"] == "ankara-north"

    # Record entry on default site, and entry + exit on ankara-north.
    default_entry = client.post(
        "/v1/parking/entry",
        headers=op_headers,
        json={"plate_text": "34ABC123", "country_code": "TR", "timestamp_ms": 1_000_000},
    )
    assert default_entry.status_code == 200

    site_headers = {**op_headers, "X-Site-ID": "ankara-north"}
    north_entry = client.post(
        "/v1/parking/entry",
        headers=site_headers,
        json={"plate_text": "06XYZ999", "country_code": "TR", "timestamp_ms": 1_000_000},
    )
    assert north_entry.status_code == 200
    north_exit = client.post(
        "/v1/parking/exit",
        headers=site_headers,
        json={"plate_text": "06XYZ999", "country_code": "TR", "timestamp_ms": 5_000_000},
    )
    assert north_exit.status_code == 200

    unknown_site_resp = client.post(
        "/v1/parking/entry",
        headers={**op_headers, "X-Site-ID": "nonexistent"},
        json={"plate_text": "35NON111", "country_code": "TR"},
    )
    assert unknown_site_resp.status_code in (400, 422)

    default_summary = client.get("/v1/sites/default/summary", headers=op_headers)
    assert default_summary.status_code == 200
    assert default_summary.json()["total_entries"] == 1
    assert default_summary.json()["total_exits"] == 0
    assert [e["plate_text"] for e in default_summary.json()["recent_events"]] == ["34ABC123"]

    north_summary = client.get("/v1/sites/ankara-north/summary", headers=op_headers)
    assert north_summary.status_code == 200
    assert north_summary.json()["total_entries"] == 1
    assert north_summary.json()["total_exits"] == 1
    assert north_summary.json()["total_revenue"] > 0.0

    # Cannot delete default site, and operator cannot delete custom site.
    assert client.request("DELETE", "/v1/sites/default", headers=admin_headers).status_code in (
        400,
        422,
    )
    assert client.request("DELETE", "/v1/sites/ankara-north", headers=op_headers).status_code == 403

    deleted = client.request("DELETE", "/v1/sites/ankara-north", headers=admin_headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
