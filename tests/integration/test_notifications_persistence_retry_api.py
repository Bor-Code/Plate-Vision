import sqlite3
from pathlib import Path
from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.db import DatabaseEngine
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.notifications import (
    AlertNotificationDispatcher,
    NotificationConfig,
    render_notification_template,
)
from plate_vision.utils.exceptions import InvalidInputError


class _StrictPgCursor:
    def __init__(self, sqlite_cur: sqlite3.Cursor) -> None:
        self._cur = sqlite_cur

    def execute(self, sql: str, params: Any = ()) -> "_StrictPgCursor":
        assert "?" not in sql, f"SQLite placeholder in PG query: {sql}"
        assert "AUTOINCREMENT" not in sql, f"SQLite AUTOINCREMENT in PG DDL: {sql}"
        if "CREATE TABLE" in sql.upper():
            assert " INTEGER " not in sql, f"32-bit INTEGER in PG DDL overflows epoch ms: {sql}"
        translated = sql.replace("BIGSERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
        translated = translated.replace(" DOUBLE PRECISION ", " REAL ").replace("%s", "?")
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


def _login_headers(client: AsgiTestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_template_rendering_and_postgres_persistence_with_retry(tmp_path: Path) -> None:
    rendered = render_notification_template(
        "ALERT {event_type}: {title} | {message} {unknown_brace}",
        event_type="stolen_hit",
        title="Plate Hit",
        message="34XYZ99",
    )
    assert rendered == "ALERT stolen_hit: Plate Hit | 34XYZ99 {unknown_brace}"
    assert "T1" in render_notification_template("", event_type="e", title="T1", message="m")

    backing = tmp_path / "pg_notif.db"
    engine = DatabaseEngine(
        "postgresql://u:p@localhost:5432/pv",
        pg_connect_factory=lambda _dsn: _StrictPgConnection(backing),
    )

    should_fail = {"flag": True}
    sent_bodies: list[str] = []

    def fake_tg(_token: str, _chat_id: str, text: str) -> None:
        if should_fail["flag"]:
            raise RuntimeError("telegram timeout")
        sent_bodies.append(text)

    cfg = NotificationConfig(
        telegram_enabled=True,
        telegram_bot_token="tok-123",
        telegram_chat_id="999",
        message_template="[{event_type}] {title}: {message}",
    )
    dispatcher = AlertNotificationDispatcher(
        config=cfg,
        telegram_transport=fake_tg,
        engine=engine,
    )
    first = dispatcher.dispatch_alert("blocklist", "Blocked", "06DENY1")
    assert len(first) == 1
    assert first[0].success is False
    failed_id = first[0].delivery_id

    # Simulate restart loading from DB
    restarted = AlertNotificationDispatcher(
        config=cfg,
        telegram_transport=fake_tg,
        engine=engine,
    )
    assert len(restarted.recent_deliveries(limit=10, failed_only=True)) == 1
    should_fail["flag"] = False
    retried = restarted.retry_delivery(failed_id)
    assert retried.success is True
    assert retried.delivery_id != failed_id
    assert sent_bodies == ["[blocklist] Blocked: 06DENY1"]
    assert len(restarted.recent_deliveries(limit=10)) == 2
    assert len(restarted.recent_deliveries(limit=10, failed_only=True)) == 1

    with pytest.raises(InvalidInputError):
        restarted.retry_delivery("ntf-missing")
    engine.close()


def test_notification_retry_and_template_endpoints_rbac(tmp_path: Path) -> None:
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

    assert client.get("/v1/admin/notifications/status", headers=op_hdr).status_code == 403
    assert client.post("/v1/admin/notifications/retry/ntf-x", headers=op_hdr).status_code == 403

    upd = client.post(
        "/v1/admin/notifications/config",
        headers=admin_hdr,
        json={
            "telegram_enabled": False,
            "telegram_chat_id": "",
            "email_enabled": False,
            "message_template": "CUSTOM {title} -> {message}",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["config"]["message_template"] == "CUSTOM {title} -> {message}"

    miss = client.post("/v1/admin/notifications/retry/ntf-missing", headers=admin_hdr)
    assert miss.status_code == 422

    status = client.get("/v1/admin/notifications/status?failed_only=true", headers=admin_hdr)
    assert status.status_code == 200
    assert status.json()["count"] == 0
