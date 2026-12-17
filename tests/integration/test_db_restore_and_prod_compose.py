import base64
from pathlib import Path
from typing import Any

import yaml

from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.backup import create_sqlite_snapshot


def _login_headers(client: AsgiTestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_db_snapshot_rotation_integrity_and_restore_api(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    domain_db = tmp_path / "domain.db"
    auth_db = tmp_path / "auth.db"
    audit_db = tmp_path / "audit.db"
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(domain_db))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(auth_db))
    monkeypatch.setenv("PLATE_VISION_AUDIT_SQLITE_PATH", str(audit_db))
    monkeypatch.setenv("PLATE_VISION_ADMIN_USERNAME", "admin")
    monkeypatch.setenv("PLATE_VISION_ADMIN_PASSWORD", "admin-pass")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_USERNAME", "operator")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_PASSWORD", "operator-pass")

    client = AsgiTestClient(create_app())
    admin_headers = _login_headers(client, "admin", "admin-pass")
    op_headers = _login_headers(client, "operator", "operator-pass")

    # Seed domain state so domain.db file exists on disk.
    entry_resp = client.post(
        "/v1/parking/entry",
        headers=op_headers,
        json={"plate_text": "34SNAP01", "country_code": "TR", "timestamp_ms": 1_000_000},
    )
    assert entry_resp.status_code == 200

    # Operator blocked on DB integrity & snapshot routes.
    assert client.get("/v1/admin/db/integrity", headers=op_headers).status_code == 403
    assert client.get("/v1/admin/db/snapshots", headers=op_headers).status_code == 403

    integrity = client.get("/v1/admin/db/integrity", headers=admin_headers)
    assert integrity.status_code == 200
    assert integrity.json()["all_ok"] is True

    # Verify snapshot rotation helper keeps at most max_snapshots=2.
    snap_dir = tmp_path / "snapshots"
    for _ in range(3):
        create_sqlite_snapshot(domain_db, snap_dir, db_name="domain", max_snapshots=2)
    assert len(list(snap_dir.glob("domain_*.db"))) == 2

    snap_resp = client.post(
        "/v1/admin/db/snapshots",
        headers=admin_headers,
        json={"db_name": "domain", "max_snapshots": 2},
    )
    assert snap_resp.status_code == 200
    snapshot_name = snap_resp.json()["snapshot_name"]

    listed_snaps = client.get("/v1/admin/db/snapshots", headers=admin_headers)
    assert listed_snaps.status_code == 200
    assert any(item["snapshot_name"] == snapshot_name for item in listed_snaps.json())

    # Reject corrupt backup payload cleanly (400/422) without touching DB.
    corrupt_b64 = base64.b64encode(b"NOT A VALID SQLITE FILE").decode("ascii")
    bad_restore = client.post(
        "/v1/admin/db/restore",
        headers=admin_headers,
        json={"db_name": "domain", "backup_base64": corrupt_b64},
    )
    assert bad_restore.status_code in (400, 422)

    # Restore valid snapshot cleanly.
    ok_restore = client.post(
        "/v1/admin/db/restore",
        headers=admin_headers,
        json={"db_name": "domain", "snapshot_name": snapshot_name},
    )
    assert ok_restore.status_code == 200
    assert ok_restore.json()["integrity_ok"] is True
    assert ok_restore.json()["restored_bytes"] > 0


def test_prod_compose_and_env_example_are_valid() -> None:
    compose_path = Path("docker/docker-compose.prod.yml")
    env_example_path = Path("docker/.env.prod.example")
    assert compose_path.exists()
    assert env_example_path.exists()

    parsed = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    services = parsed["services"]
    assert "postgres" in services
    assert "redis" in services
    assert "plate-vision" in services
    assert "postgres:16-alpine" in services["postgres"]["image"]
    assert "redis:7-alpine" in services["redis"]["image"]
    assert "healthcheck" in services["postgres"]
    assert "healthcheck" in services["redis"]
    assert "healthcheck" in services["plate-vision"]

    env_text = env_example_path.read_text(encoding="utf-8")
    assert "PLATE_VISION_DATABASE_URL=" in env_text
    assert "POSTGRES_PASSWORD=" in env_text
