import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.vouchers import ParkingVoucherManager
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


def test_voucher_discount_types_quota_expiry_and_pg_restart(tmp_path: Path) -> None:
    backing = tmp_path / "pg_vch.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )
    mgr = ParkingVoucherManager(engine)
    mgr.create_voucher(
        code="CINEMA2H",
        partner_name="CinemaMax",
        discount_type="free_hours",
        discount_value=2.0,
        max_uses=1,
    )
    mgr.create_voucher(
        code="HALF50",
        partner_name="Cafe",
        discount_type="percent",
        discount_value=50.0,
    )
    mgr.create_voucher(
        code="FLAT30",
        partner_name="Market",
        discount_type="fixed_amount",
        discount_value=30.0,
    )
    mgr.create_voucher(
        code="OLDEXP",
        partner_name="Old",
        discount_type="fixed_amount",
        discount_value=10.0,
        expires_epoch_ms=1_000,
    )

    with pytest.raises(InvalidInputError):
        mgr.create_voucher(
            code="BADPCT",
            partner_name="X",
            discount_type="percent",
            discount_value=150.0,
        )

    restarted = ParkingVoucherManager(engine)
    r1 = restarted.redeem_voucher(
        code="cinema2h",
        plate_text="34 vch 1",
        base_amount=160.0,
        hourly_rate=50.0,
    )
    assert r1.discount_amount == 100.0
    assert r1.final_amount == 60.0

    with pytest.raises(InvalidInputError):
        restarted.redeem_voucher(code="CINEMA2H", plate_text="34VCH2", base_amount=100.0)

    r2 = restarted.redeem_voucher(code="HALF50", plate_text="34VCH2", base_amount=120.0)
    assert r2.discount_amount == 60.0
    r3 = restarted.redeem_voucher(code="FLAT30", plate_text="34VCH3", base_amount=20.0)
    assert r3.discount_amount == 20.0
    assert r3.final_amount == 0.0

    with pytest.raises(InvalidInputError):
        restarted.redeem_voucher(
            code="OLDEXP",
            plate_text="34VCH4",
            base_amount=50.0,
            now_epoch_ms=2_000,
        )
    restarted.toggle_voucher("HALF50", active=False)
    with pytest.raises(InvalidInputError):
        restarted.redeem_voucher(code="HALF50", plate_text="34VCH5", base_amount=50.0)

    assert restarted.summary().total_redemptions == 3
    assert restarted.summary().total_discount_given == 180.0
    engine.close()


def test_vouchers_api_and_rbac(tmp_path: Path) -> None:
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
            "/v1/admin/facility/vouchers",
            headers=op_hdr,
            json={"code": "NOOP1", "partner_name": "X", "discount_value": 1.0},
        ).status_code
        == 403
    )
    created = client.post(
        "/v1/admin/facility/vouchers",
        headers=admin_hdr,
        json={
            "code": "MALL1H",
            "partner_name": "Mall",
            "discount_type": "free_hours",
            "discount_value": 1.0,
        },
    )
    assert created.status_code == 200
    redeemed = client.post(
        "/v1/facility/vouchers/redeem",
        headers=op_hdr,
        json={"code": "MALL1H", "plate_text": "06VCH1", "base_amount": 80.0},
    )
    assert redeemed.status_code == 200
    assert redeemed.json()["final_amount"] == 30.0
    toggled = client.post(
        "/v1/admin/facility/vouchers/MALL1H/toggle",
        headers=admin_hdr,
        json={"active": False},
    )
    assert toggled.status_code == 200
    assert toggled.json()["active"] is False
    assert client.get("/v1/facility/vouchers", headers=op_hdr).status_code == 200
