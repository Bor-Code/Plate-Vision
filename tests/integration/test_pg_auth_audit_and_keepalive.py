import sqlite3
import time
from pathlib import Path
from typing import Any

import yaml

from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.auth import SessionManager
from plate_vision.utils.storage import DatabasePredictionStore, PredictionAuditRecord


class _StrictPgCursor:
    def __init__(self, sqlite_cur: sqlite3.Cursor) -> None:
        self._cur = sqlite_cur

    @property
    def lastrowid(self) -> int | None:
        return self._cur.lastrowid

    def execute(self, sql: str, params: Any = ()) -> "_StrictPgCursor":
        assert "?" not in sql, f"SQLite placeholder in PG query: {sql}"
        assert "AUTOINCREMENT" not in sql, f"SQLite AUTOINCREMENT in PG DDL: {sql}"
        assert "INSERT OR REPLACE" not in sql.upper(), f"SQLite INSERT OR REPLACE in PG: {sql}"
        if "CREATE TABLE" in sql.upper():
            assert " INTEGER " not in sql, f"32-bit INTEGER in PG DDL overflows epoch ms: {sql}"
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


class _StrictPgConnection:
    def __init__(self, db_path: Path) -> None:
        self._conn = sqlite3.connect(db_path, check_same_thread=False)

    def cursor(self) -> _StrictPgCursor:
        return _StrictPgCursor(self._conn.cursor())

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


def test_postgres_session_manager_and_audit_store_persistence(tmp_path: Path) -> None:
    backing = tmp_path / "pg_auth_audit.db"
    pg_url = "postgresql://u:p@localhost:5432/platevision"
    engine = DatabaseEngine(pg_url, pg_connect_factory=lambda _dsn: _StrictPgConnection(backing))

    base_now = time.time()
    sessions = SessionManager(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
        db_path=None,
        engine=engine,
        max_failed_attempts=5,
        lockout_seconds=120.0,
    )
    created = sessions.create_user(
        username="gate2",
        password="gate2-password",
        role="operator",
        display_name="Gate 2",
    )
    assert created.username == "gate2"

    auth_res = sessions.authenticate("gate2", "gate2-password", now=base_now)
    assert auth_res is not None
    tok, user = auth_res
    assert user.username == "gate2"

    for idx in range(5):
        assert sessions.authenticate("operator", "bad", now=base_now + 10 + idx) is None
    locked, _ = sessions.is_locked_out("operator", now=base_now + 15)
    assert locked is True

    # Simulate process restart using only the PostgreSQL engine (no SQLite path)
    restarted = SessionManager(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
        db_path=None,
        engine=engine,
    )
    restored_user = restarted.get_session(tok, now=base_now + 30)
    assert restored_user is not None
    assert restored_user.username == "gate2"
    still_locked, _ = restarted.is_locked_out("operator", now=base_now + 30)
    assert still_locked is True
    assert len(restarted.list_auth_audit(limit=20)) >= 6
    assert restarted.delete_user("gate2") is True

    store = DatabasePredictionStore(engine)
    rec = PredictionAuditRecord(
        payload_sha256="a" * 64,
        country_code="TR",
        plate_texts=("34PG001",),
        confidences=(0.97,),
        latency_ms=12.4,
        cached=False,
        timestamp_epoch_ms=2_000_000,
    )
    store.save(rec)
    assert [r.plate_texts for r in store.list_records(limit=10)] == [("34PG001",)]
    assert len(store.search_by_plate("34PG")) == 1
    assert store.summarize().total_records == 1
    assert store.prune_older_than(2_000_001) == 1
    assert store.list_records() == ()

    sample_ddl = (
        "CREATE TABLE t "
        "(id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, val REAL NOT NULL);"
    )
    pg_ddl = engine.adapt_ddl(sample_ddl)
    assert "BIGSERIAL PRIMARY KEY" in pg_ddl
    assert " BIGINT " in pg_ddl
    assert " DOUBLE PRECISION " in pg_ddl
    assert " INTEGER " not in pg_ddl
    sqlite_engine = DatabaseEngine("sqlite:///:memory:")
    assert sqlite_engine.adapt_ddl(sample_ddl) == sample_ddl
    sqlite_engine.close()

    engine.close()


def test_keepalive_endpoints_and_workflow_config() -> None:
    client = AsgiTestClient(create_app())
    assert client.get("/healthz").status_code == 200
    assert client.request("HEAD", "/healthz").status_code == 200
    ping_get = client.get("/ping")
    assert ping_get.status_code == 200
    assert ping_get.json()["status"] == "ok"
    assert client.request("HEAD", "/ping").status_code == 200

    wf = yaml.safe_load(Path(".github/workflows/keepalive.yml").read_text(encoding="utf-8"))
    assert "RENDER_HEALTHCHECK_URL" in str(wf)
    assert "Dockerfile" in Path("docker/Dockerfile").name
    assert "INSTALL_POSTGRES=true" in Path("docker/Dockerfile").read_text(encoding="utf-8")
