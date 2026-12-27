import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.accessibility import AccessibilityAssistanceManager
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.utils.exceptions import InvalidInputError


class _StrictPgCursor:
    def __init__(self, cur: sqlite3.Cursor) -> None:
        self._cur = cur

    def execute(self, sql: str, params: Any = ()) -> "_StrictPgCursor":
        assert "?" not in sql
        assert "AUTOINCREMENT" not in sql
        if "CREATE TABLE" in sql.upper():
            assert " INTEGER " not in sql
        translated = sql.replace("BIGSERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
        translated = translated.replace(" DOUBLE PRECISION ", " REAL ").replace("%s", "?")
        self._cur.execute(translated, tuple(params))
        return self

    def fetchone(self) -> Any:
        return self._cur.fetchone()

    def fetchall(self) -> Any:
        return self._cur.fetchall()


class _StrictPgConnection:
    def __init__(self, path: Path) -> None:
        self._conn = sqlite3.connect(path, check_same_thread=False)

    def cursor(self) -> _StrictPgCursor:
        return _StrictPgCursor(self._conn.cursor())

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


def _login_headers(client: AsgiTestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_accessibility_postgres_sla_and_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_acc.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = AccessibilityAssistanceManager(engine)
    r1 = mgr.create_request(
        plate_text="34 acc 1",
        need_type="wheelchair",
        location="K1 Entrance",
        created_epoch_ms=2_000_000,
    )
    assert r1.plate_text == "34ACC1"

    restarted = AccessibilityAssistanceManager(engine)
    disp = restarted.update_request(
        r1.request_id,
        status="dispatched",
        attendant="ayse",
        assigned_bay="a11",
    )
    assert disp.assigned_bay == "A11"
    done = restarted.update_request(
        r1.request_id,
        status="completed",
        now_epoch_ms=2_000_000 + 8 * 60_000,
    )
    assert done.status == "completed"
    summary = restarted.summary()
    assert summary.completed_count == 1
    assert summary.avg_response_minutes == 8.0
    assert len(restarted.summary(status="completed").requests) == 1
    with pytest.raises(InvalidInputError):
        restarted.update_request("acc-missing", status="cancelled")
    engine.close()


def test_accessibility_api_endpoints(tmp_path: Path) -> None:
    cfg = ServingConfig(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
        domain_sqlite_path=tmp_path / "domain.db",
    )
    client = AsgiTestClient(create_app(config=cfg))
    op_hdr = _login_headers(client, "operator", "operator-password")

    created = client.post(
        "/v1/campus/accessibility",
        headers=op_hdr,
        json={"plate_text": "06ACC9", "need_type": "escort", "location": "K1 Gate"},
    )
    assert created.status_code == 200
    rid = created.json()["request_id"]
    upd = client.post(
        f"/v1/campus/accessibility/{rid}/status",
        headers=op_hdr,
        json={"status": "dispatched", "attendant": "support1", "assigned_bay": "A12"},
    )
    assert upd.status_code == 200
    assert (
        client.get("/v1/campus/accessibility?status=dispatched", headers=op_hdr).status_code == 200
    )
    assert (
        client.post(
            "/v1/campus/accessibility/acc-none/status",
            headers=op_hdr,
            json={"status": "completed"},
        ).status_code
        == 422
    )
