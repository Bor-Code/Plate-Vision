import io
import json
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path

from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app


def test_admin_system_diagnostics_and_sqlite_backup_zip(tmp_path: Path) -> None:
    cfg = ServingConfig(
        audit_sqlite_path=tmp_path / "audit.db",
        domain_sqlite_path=tmp_path / "domain.db",
        auth_sqlite_path=tmp_path / "auth.db",
    )
    app = create_app(config=cfg)
    client = AsgiTestClient(app)

    admin_token = client.post(
        "/v1/auth/login",
        json={"username": "admin", "password": "admin123"},
    ).json()["token"]
    op_token = client.post(
        "/v1/auth/login",
        json={"username": "operator", "password": "operator123"},
    ).json()["token"]
    admin_hdrs = {"Authorization": f"Bearer {admin_token}"}
    op_hdrs = {"Authorization": f"Bearer {op_token}"}

    assert (
        client.post(
            "/v1/parking/entry",
            json={"plate_text": "34BAK01", "country_code": "TR", "timestamp_ms": 1_700_000_000_000},
            headers=op_hdrs,
        ).status_code
        == 200
    )

    assert client.get("/v1/admin/diagnostics", headers=op_hdrs).status_code == 403
    assert client.get("/v1/admin/backup.zip", headers=op_hdrs).status_code == 403

    diag = client.get("/v1/admin/diagnostics", headers=admin_hdrs)
    assert diag.status_code == 200
    diag_data = diag.json()
    assert diag_data["active_parking_sessions"] == 1
    db_names = {db["name"] for db in diag_data["databases"]}
    assert {"domain", "auth"} <= db_names

    backup_resp = client.get("/v1/admin/backup.zip", headers=admin_hdrs)
    assert backup_resp.status_code == 200
    assert backup_resp.headers["content-type"] == "application/zip"

    with zipfile.ZipFile(io.BytesIO(backup_resp.body), "r") as zf:
        names = set(zf.namelist())
        assert "manifest.json" in names
        assert "sqlite/domain.db" in names
        assert "sqlite/auth.db" in names
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        assert manifest["active_parking_sessions"] == 1

        with tempfile.TemporaryDirectory() as check_dir:
            snap_path = Path(check_dir) / "domain.db"
            snap_path.write_bytes(zf.read("sqlite/domain.db"))
            with closing(sqlite3.connect(snap_path)) as conn:
                cnt_row = conn.execute("SELECT COUNT(*) FROM parking_active_sessions;").fetchone()
                assert cnt_row is not None
                assert int(cnt_row[0]) == 1
