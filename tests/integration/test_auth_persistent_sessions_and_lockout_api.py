import hashlib
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.auth import SessionManager, is_admin_only_path


def test_session_manager_persists_hashed_tokens_and_expires_lockouts(tmp_path: Path) -> None:
    auth_db = tmp_path / "auth.db"
    base_now = time.time()
    manager = SessionManager(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
        ttl_seconds=600.0,
        db_path=auth_db,
        max_failed_attempts=5,
        lockout_seconds=120.0,
    )

    auth_result = manager.authenticate("operator", "operator-password", now=base_now)
    assert auth_result is not None
    raw_token, user = auth_result
    assert user.username == "operator"

    expected_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    with closing(sqlite3.connect(auth_db)) as conn:
        stored_tokens = [
            str(row[0]) for row in conn.execute("SELECT token FROM auth_sessions;").fetchall()
        ]
    assert stored_tokens == [expected_hash]
    assert raw_token not in stored_tokens

    restarted = SessionManager(
        admin_username="admin",
        admin_password="admin-password",
        operator_username="operator",
        operator_password="operator-password",
        ttl_seconds=600.0,
        db_path=auth_db,
        max_failed_attempts=5,
        lockout_seconds=120.0,
    )
    restored_user = restarted.get_session(raw_token, now=base_now + 100.0)
    assert restored_user is not None
    assert restored_user.username == "operator"

    for idx in range(4):
        assert restarted.authenticate("operator", "bad", now=base_now + 200.0 + idx) is None
        locked, _ = restarted.is_locked_out("operator", now=base_now + 200.0 + idx)
        assert locked is False

    assert restarted.authenticate("operator", "bad", now=base_now + 204.0) is None
    locked, retry_after = restarted.is_locked_out("operator", now=base_now + 204.0)
    assert locked is True
    assert retry_after > 100.0
    assert restarted.authenticate("operator", "operator-password", now=base_now + 210.0) is None

    # After lockout expires (204 + 120 = 324), login succeeds again.
    unblocked = restarted.authenticate("operator", "operator-password", now=base_now + 325.0)
    assert unblocked is not None
    assert is_admin_only_path("/v1/auth/audit", "GET") is True

    with pytest.raises(ValueError, match="max_failed_attempts"):
        SessionManager(
            admin_username="a",
            admin_password="a",
            operator_username="o",
            operator_password="o",
            max_failed_attempts=0,
        )
    with pytest.raises(ValueError, match="lockout_seconds"):
        SessionManager(
            admin_username="a",
            admin_password="a",
            operator_username="o",
            operator_password="o",
            lockout_seconds=0.0,
        )


def test_auth_lockout_unlock_and_audit_api_flow(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    auth_db = tmp_path / "auth_api.db"
    domain_db = tmp_path / "domain_api.db"
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(auth_db))
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(domain_db))
    monkeypatch.setenv("PLATE_VISION_ADMIN_USERNAME", "boss")
    monkeypatch.setenv("PLATE_VISION_ADMIN_PASSWORD", "boss-secret")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_USERNAME", "gate1")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_PASSWORD", "gate-secret")

    client = AsgiTestClient(create_app())

    for _ in range(4):
        fail_resp = client.post("/v1/auth/login", json={"username": "gate1", "password": "wrong"})
        assert fail_resp.status_code == 401

    lock_resp = client.post("/v1/auth/login", json={"username": "gate1", "password": "wrong"})
    assert lock_resp.status_code == 429
    assert lock_resp.json()["error_code"] == "RATE_LIMITED"
    assert int(lock_resp.headers["retry-after"]) >= 1

    # Even with the correct password, locked user gets 429 until admin unlocks.
    blocked_valid = client.post(
        "/v1/auth/login", json={"username": "gate1", "password": "gate-secret"}
    )
    assert blocked_valid.status_code == 429

    admin_login = client.post(
        "/v1/auth/login", json={"username": "boss", "password": "boss-secret"}
    )
    assert admin_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['token']}"}

    unlock_resp = client.post("/v1/auth/users/gate1/unlock", headers=admin_headers)
    assert unlock_resp.status_code == 200
    assert unlock_resp.json()["unlocked"] is True

    op_login = client.post("/v1/auth/login", json={"username": "gate1", "password": "gate-secret"})
    assert op_login.status_code == 200
    op_token = op_login.json()["token"]
    op_headers = {"Authorization": f"Bearer {op_token}"}

    # Operator token must survive full app restart (persistent SQLite session).
    restarted_client = AsgiTestClient(create_app())
    me_after_restart = restarted_client.get("/v1/auth/me", headers=op_headers)
    assert me_after_restart.status_code == 200
    assert me_after_restart.json()["username"] == "gate1"

    # Operator cannot read /v1/auth/audit or unlock users.
    assert restarted_client.get("/v1/auth/audit", headers=op_headers).status_code == 403
    assert (
        restarted_client.post("/v1/auth/users/gate1/unlock", headers=op_headers).status_code == 403
    )

    logout_resp = restarted_client.post("/v1/auth/logout", headers=op_headers)
    assert logout_resp.status_code == 200
    assert logout_resp.json()["logged_out"] is True

    audit_resp = restarted_client.get(
        "/v1/auth/audit?limit=20&username=gate1",
        headers=admin_headers,
    )
    assert audit_resp.status_code == 200
    events = audit_resp.json()["events"]
    event_types = {item["event_type"] for item in events}
    assert {"login_failed", "login_locked", "user_unlocked", "login_success", "logout"} <= (
        event_types
    )
