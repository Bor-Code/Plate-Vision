import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.retrieval import VehicleRetrievalManager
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


def test_retrieval_postgres_workflow_and_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_ret.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = VehicleRetrievalManager(engine)
    req = mgr.create_request(
        plate_text="34 val 10",
        ticket_code="TK-9",
        pickup_gate="VIP Gate",
        eta_minutes=6,
    )
    assert req.plate_text == "34VAL10"
    assert req.status == "requested"

    restarted = VehicleRetrievalManager(engine)
    assert (
        restarted.update_request(req.request_id, status="assigned", valet_runner="ali").status
        == "assigned"
    )
    assert (
        restarted.update_request(req.request_id, status="preparing", eta_minutes=3).eta_minutes == 3
    )
    at_gate = restarted.update_request(req.request_id, status="at_gate")
    assert at_gate.eta_minutes == 0
    assert len(restarted.summary(status="at_gate").requests) == 1
    assert restarted.update_request(req.request_id, status="handed_over").status == "handed_over"
    assert restarted.summary().handed_over_count == 1
    with pytest.raises(InvalidInputError):
        restarted.update_request("ret-none", status="at_gate")
    engine.close()


def test_retrieval_api_endpoints(tmp_path: Path) -> None:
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
        "/v1/commerce/retrieval",
        headers=op_hdr,
        json={"plate_text": "06VAL55", "pickup_gate": "Gate B", "eta_minutes": 4},
    )
    assert created.status_code == 200
    rid = created.json()["request_id"]

    upd = client.post(
        f"/v1/commerce/retrieval/{rid}/status",
        headers=op_hdr,
        json={"status": "assigned", "valet_runner": "mehmet"},
    )
    assert upd.status_code == 200
    assert upd.json()["valet_runner"] == "mehmet"

    board = client.get("/v1/commerce/retrieval", headers=op_hdr)
    assert board.status_code == 200
    assert board.json()["active_count"] == 1
    assert (
        client.post(
            "/v1/commerce/retrieval/ret-missing/status",
            headers=op_hdr,
            json={"status": "cancelled"},
        ).status_code
        == 422
    )
