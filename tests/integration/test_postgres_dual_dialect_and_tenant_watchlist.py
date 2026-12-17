import sqlite3
from pathlib import Path
from typing import Any

from plate_vision.db import (
    DEFAULT_MIGRATIONS,
    DatabaseEngine,
    JobQueueManager,
    MigrationRunner,
    SiteRegistryManager,
    redact_database_url,
)
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.auth import is_admin_only_path


class _PgCursorShim:
    def __init__(self, sqlite_cur: sqlite3.Cursor) -> None:
        self._cur = sqlite_cur

    @property
    def lastrowid(self) -> int | None:
        return self._cur.lastrowid

    def execute(self, sql: str, params: Any = ()) -> "_PgCursorShim":
        assert "?" not in sql, f"Unexpected SQLite placeholder in PG query: {sql}"
        assert "AUTOINCREMENT" not in sql, f"Unexpected AUTOINCREMENT in PG DDL: {sql}"
        assert "rowid" not in sql.lower(), f"Unexpected SQLite rowid in PG query: {sql}"
        translated = (
            sql.replace("BIGSERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
            .replace(" DOUBLE PRECISION ", " REAL ")
            .replace("%s", "?")
        )
        self._cur.execute(translated, tuple(params))
        return self

    def fetchone(self) -> Any:
        return self._cur.fetchone()

    def fetchall(self) -> Any:
        return self._cur.fetchall()


class _PgConnectionShim:
    """DB-API 2.0 connection without direct .execute(), backed by a shared sqlite3 file."""

    def __init__(self, db_path: Path) -> None:
        self._conn = sqlite3.connect(db_path, check_same_thread=False)

    def cursor(self) -> _PgCursorShim:
        return _PgCursorShim(self._conn.cursor())

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


def _login_headers(client: AsgiTestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_postgresql_dual_dialect_engine_migrations_sites_and_jobs(tmp_path: Path) -> None:
    backing_file = tmp_path / "pg_sim.db"
    pg_url = "postgresql://plate_user:supersecret@db.internal:5432/plate_vision"

    assert redact_database_url(pg_url) == (
        "postgresql://plate_user:***@db.internal:5432/plate_vision"
    )

    engine = DatabaseEngine(
        pg_url,
        pg_connect_factory=lambda _dsn: _PgConnectionShim(backing_file),
    )

    health = engine.health_check()
    assert health.dialect == "postgresql"
    assert health.integrity_ok is True
    assert "supersecret" not in health.path_display
    assert "***@" in health.path_display

    runner = MigrationRunner(engine)
    mig_report = runner.upgrade()
    assert mig_report.dialect == "postgresql"
    assert mig_report.applied_count == len(DEFAULT_MIGRATIONS)
    assert mig_report.current_version == "V004"

    sites = SiteRegistryManager(engine)
    site2 = sites.create_site(site_id="izmir-bay", name="Izmir Bay Terminal", capacity=200)
    assert site2.site_id == "izmir-bay"
    act = sites.record_activity(
        site_id="izmir-bay",
        event_type="exit",
        plate_text="35BAY001",
        amount=45.0,
        created_epoch_ms=2_000_000,
    )
    assert act.activity_id >= 1
    assert sites.get_site_summary("izmir-bay").total_revenue == 45.0

    entry = sites.upsert_site_watchlist(
        site_id="izmir-bay",
        plate_text="35 VIP 99",
        category="vip",
        reason="Tenant executive",
    )
    assert entry.plate_text == "35VIP99"
    assert sites.check_site_watchlist("default", "35VIP99") is None
    assert sites.check_site_watchlist("izmir-bay", "35VIP99") is not None

    jobs = JobQueueManager(engine)
    job = jobs.enqueue("audit_digest", {"site": "izmir-bay"}, now_epoch_ms=1000)
    processed = jobs.process_due_jobs(lambda r: f"pg-ok:{r.job_type}", now_epoch_ms=1000)
    assert len(processed) == 1
    assert jobs.get_job(job.job_id).status == "completed"
    engine.close()


def test_tenant_watchlist_isolation_and_rbac_api(monkeypatch: Any, tmp_path: Path) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "auth.db"))
    monkeypatch.setenv("PLATE_VISION_ADMIN_USERNAME", "admin")
    monkeypatch.setenv("PLATE_VISION_ADMIN_PASSWORD", "admin-pass")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_USERNAME", "operator")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_PASSWORD", "operator-pass")

    assert is_admin_only_path("/v1/sites/izmir-bay/watchlist", "GET") is False
    assert is_admin_only_path("/v1/sites/izmir-bay/watchlist", "POST") is True
    assert is_admin_only_path("/v1/sites/izmir-bay/watchlist/35VIP99", "DELETE") is True

    client = AsgiTestClient(create_app())
    admin_headers = _login_headers(client, "admin", "admin-pass")
    op_headers = _login_headers(client, "operator", "operator-pass")

    created_site = client.post(
        "/v1/sites",
        headers=admin_headers,
        json={"site_id": "izmir-bay", "name": "Izmir Bay", "capacity": 80},
    )
    assert created_site.status_code == 200

    assert (
        client.post(
            "/v1/sites/izmir-bay/watchlist",
            headers=op_headers,
            json={"plate_text": "35VIP99", "category": "vip"},
        ).status_code
        == 403
    )

    upserted = client.post(
        "/v1/sites/izmir-bay/watchlist",
        headers=admin_headers,
        json={
            "plate_text": "35VIP99",
            "country_code": "TR",
            "category": "vip",
            "reason": "Port pass",
        },
    )
    assert upserted.status_code == 200
    assert upserted.json()["site_id"] == "izmir-bay"

    izmir_wl = client.get("/v1/sites/izmir-bay/watchlist", headers=op_headers)
    default_wl = client.get("/v1/sites/default/watchlist", headers=op_headers)
    assert izmir_wl.status_code == 200
    assert default_wl.status_code == 200
    assert izmir_wl.json()["count"] == 1
    assert default_wl.json()["count"] == 0

    removed = client.request(
        "DELETE",
        "/v1/sites/izmir-bay/watchlist/35VIP99",
        headers=admin_headers,
    )
    assert removed.status_code == 200
    assert removed.json()["removed"] is True
