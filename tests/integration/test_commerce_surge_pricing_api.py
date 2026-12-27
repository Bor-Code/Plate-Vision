import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.surge_pricing import DynamicSurgePricingEngine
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


def test_surge_pricing_postgres_rules_and_quotes(tmp_path: Path) -> None:
    backing = tmp_path / "pg_srg.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = DynamicSurgePricingEngine(engine)
    assert mgr.summary().total_rules == 2

    assert (
        mgr.quote_price(base_hourly_rate=50.0, hours=2.0, occupancy_pct=50.0).final_total == 100.0
    )
    assert (
        mgr.quote_price(base_hourly_rate=50.0, hours=2.0, occupancy_pct=85.0).final_total == 125.0
    )
    assert (
        mgr.quote_price(base_hourly_rate=50.0, hours=2.0, occupancy_pct=95.0).final_total == 150.0
    )

    ev_rule = mgr.create_rule(
        name="Concert Peak",
        min_occupancy_pct=0.0,
        multiplier=2.0,
        event_tag="concert",
    )
    restarted = DynamicSurgePricingEngine(engine)
    q_ev = restarted.quote_price(
        base_hourly_rate=50.0,
        hours=2.0,
        occupancy_pct=40.0,
        event_tag="CONCERT",
    )
    assert q_ev.final_total == 200.0
    restarted.toggle_rule(ev_rule.rule_id, active=False)
    assert (
        restarted.quote_price(
            base_hourly_rate=50.0,
            hours=2.0,
            occupancy_pct=40.0,
            event_tag="concert",
        ).final_total
        == 100.0
    )
    with pytest.raises(InvalidInputError):
        restarted.toggle_rule("srg-missing", active=False)
    engine.close()


def test_surge_pricing_api_and_rbac(tmp_path: Path) -> None:
    cfg = ServingConfig(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
        domain_sqlite_path=tmp_path / "domain.db",
    )
    client = AsgiTestClient(create_app(config=cfg))
    admin_hdr = _login_headers(client, "admin", "admin-password")
    op_hdr = _login_headers(client, "operator", "operator-password")

    assert (
        client.post(
            "/v1/admin/commerce/pricing/rules",
            headers=op_hdr,
            json={"name": "Nope", "min_occupancy_pct": 50.0, "multiplier": 1.2},
        ).status_code
        == 403
    )
    rule = client.post(
        "/v1/admin/commerce/pricing/rules",
        headers=admin_hdr,
        json={
            "name": "Match Day",
            "min_occupancy_pct": 0.0,
            "multiplier": 1.8,
            "event_tag": "match",
        },
    )
    assert rule.status_code == 200
    rid = rule.json()["rule_id"]

    quote = client.post(
        "/v1/commerce/pricing/quote",
        headers=op_hdr,
        json={"base_hourly_rate": 50.0, "hours": 1.0, "occupancy_pct": 20.0, "event_tag": "match"},
    )
    assert quote.status_code == 200
    assert quote.json()["final_total"] == 90.0

    tog = client.post(
        f"/v1/admin/commerce/pricing/rules/{rid}/toggle",
        headers=admin_hdr,
        json={"active": False},
    )
    assert tog.status_code == 200
    assert client.get("/v1/commerce/pricing/surge", headers=op_hdr).status_code == 200
