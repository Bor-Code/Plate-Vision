from pathlib import Path
from typing import Any

import pytest

from plate_vision.db import (
    DEFAULT_MIGRATIONS,
    DatabaseEngine,
    MigrationRunner,
    MigrationStep,
    parse_database_url,
)
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.utils.exceptions import ConfigurationError, DataIOError


def test_database_engine_url_parsing_wal_and_postgresql_guard(tmp_path: Path) -> None:
    mem = parse_database_url(None)
    assert mem.dialect == "sqlite"
    assert mem.is_memory is True

    pg = parse_database_url("postgresql://user:pass@localhost:5432/platevision")
    assert pg.dialect == "postgresql"
    assert pg.is_memory is False

    with pytest.raises(ConfigurationError, match="Unsupported database URL"):
        parse_database_url("mysql://localhost/db")

    engine_pg_err: ConfigurationError | None = None
    try:
        pg_engine = DatabaseEngine("postgresql://user:pass@localhost:5432/platevision")
        assert pg_engine.adapt_sql("SELECT * FROM sites WHERE site_id = ?") == (
            "SELECT * FROM sites WHERE site_id = %s"
        )
    except ConfigurationError as exc:
        engine_pg_err = exc
    if engine_pg_err is not None:
        assert "psycopg" in engine_pg_err.message

    db_file = tmp_path / "wal_test.db"
    eng = DatabaseEngine(f"sqlite:///{db_file}")
    assert eng.adapt_sql("SELECT ?") == "SELECT ?"
    runner = MigrationRunner(eng)
    report1 = runner.upgrade()
    assert report1.current_version == DEFAULT_MIGRATIONS[-1].version
    assert report1.pending_count == 0
    assert report1.applied_count == len(DEFAULT_MIGRATIONS)

    # Second run is idempotent; altered checksum raises DataIOError
    report2 = runner.upgrade()
    assert report2.applied_count == len(DEFAULT_MIGRATIONS)

    health = eng.health_check()
    assert health.dialect == "sqlite"
    assert health.wal_mode == "wal"
    assert health.integrity_ok is True
    assert health.foreign_keys is True

    tampered = (MigrationStep(version="V001", name="core_sites", sql_statements=("SELECT 1;",)),)
    with pytest.raises(DataIOError, match="Checksum mismatch"):
        MigrationRunner(eng, steps=tampered).upgrade()
    eng.close()


def test_admin_database_status_and_migrate_endpoints(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    domain_db = tmp_path / "engine_domain.db"
    auth_db = tmp_path / "engine_auth.db"
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(domain_db))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(auth_db))

    client = AsgiTestClient(create_app())
    admin_tok = client.post(
        "/v1/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["token"]
    op_tok = client.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    admin_headers = {"Authorization": f"Bearer {admin_tok}"}
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    assert client.get("/v1/admin/db/status", headers=op_headers).status_code == 403
    assert client.post("/v1/admin/db/migrate", headers=op_headers).status_code == 403

    st = client.get("/v1/admin/db/status", headers=admin_headers)
    assert st.status_code == 200
    body = st.json()
    assert body["health"]["wal_mode"] == "wal"
    assert body["health"]["integrity_ok"] is True
    assert body["migrations"]["applied_count"] >= 3
    assert body["migrations"]["pending_count"] == 0

    mig = client.post("/v1/admin/db/migrate", headers=admin_headers)
    assert mig.status_code == 200
    assert mig.json()["pending_count"] == 0
