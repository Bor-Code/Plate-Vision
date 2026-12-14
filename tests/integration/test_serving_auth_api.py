from typing import Any

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.auth import SessionManager, extract_session_token, is_admin_only_path


def test_session_manager_auth_ttl_and_eviction() -> None:
    with pytest.raises(ValueError, match="ttl_seconds"):
        SessionManager(
            admin_username="admin",
            admin_password="a",
            operator_username="operator",
            operator_password="o",
            ttl_seconds=0.0,
        )
    with pytest.raises(ValueError, match="max_sessions"):
        SessionManager(
            admin_username="admin",
            admin_password="a",
            operator_username="operator",
            operator_password="o",
            max_sessions=0,
        )

    manager = SessionManager(
        admin_username="admin",
        admin_password="secret",
        operator_username="operator",
        operator_password="oppass",
        ttl_seconds=10.0,
        max_sessions=2,
    )
    assert manager.authenticate("admin", "wrong") is None
    assert manager.get_session(None) is None
    assert manager.revoke("") is False

    res1 = manager.authenticate("admin", "secret", now=100.0)
    assert res1 is not None
    tok1, user1 = res1
    assert user1.role == "admin"
    assert manager.get_session(tok1, now=105.0) == user1
    assert manager.get_session(tok1, now=111.0) is None

    res2 = manager.authenticate("operator", "oppass", now=200.0)
    res3 = manager.authenticate("admin", "secret", now=201.0)
    res4 = manager.authenticate("operator", "oppass", now=202.0)
    assert res2 is not None
    assert res3 is not None
    assert res4 is not None
    tok2, _ = res2
    tok3, _ = res3
    tok4, _ = res4
    # Oldest session was evicted to stay within max_sessions=2
    assert manager.get_session(tok2, now=203.0) is None
    assert manager.get_session(tok3, now=203.0) is not None
    assert manager.revoke(tok4) is True
    assert manager.get_session(tok4, now=203.0) is None

    assert extract_session_token({"Authorization": "Bearer abc123"}) == "abc123"
    assert extract_session_token({"X-Session-Token": "tok-xyz"}) == "tok-xyz"
    assert extract_session_token({}) is None

    assert is_admin_only_path("/v1/info", "GET") is True
    assert is_admin_only_path("/v1/audit/recent", "GET") is True
    assert is_admin_only_path("/v1/watchlist/entries", "GET") is True
    assert is_admin_only_path("/v1/watchlist/check", "POST") is False
    assert is_admin_only_path("/v1/parking/status", "GET") is False


def test_auth_login_me_logout_and_role_enforcement(monkeypatch: Any) -> None:
    monkeypatch.setenv("PLATE_VISION_ADMIN_USERNAME", "boss")
    monkeypatch.setenv("PLATE_VISION_ADMIN_PASSWORD", "boss-pw")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_USERNAME", "gate")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_PASSWORD", "gate-pw")

    client = AsgiTestClient(create_app())

    bad_resp = client.post("/v1/auth/login", json={"username": "boss", "password": "wrong"})
    assert bad_resp.status_code == 401
    assert bad_resp.json()["error_code"] == "UNAUTHORIZED"

    unauth_me = client.get("/v1/auth/me")
    assert unauth_me.status_code == 401

    invalid_token_info = client.get("/v1/info", headers={"Authorization": "Bearer invalid-tok"})
    assert invalid_token_info.status_code == 401

    op_login = client.post("/v1/auth/login", json={"username": "gate", "password": "gate-pw"})
    assert op_login.status_code == 200
    op_payload = op_login.json()
    assert op_payload["user"]["role"] == "operator"
    op_headers = {"Authorization": f"Bearer {op_payload['token']}"}

    op_me = client.get("/v1/auth/me", headers=op_headers)
    assert op_me.status_code == 200
    assert op_me.json()["role"] == "operator"

    # Operator can use parking & watchlist/check, but is forbidden from admin endpoints
    assert client.get("/v1/parking/status", headers=op_headers).status_code == 200
    assert (
        client.post(
            "/v1/watchlist/check",
            json={"plate_text": "34ABC123", "country_code": "TR"},
            headers=op_headers,
        ).status_code
        == 200
    )
    for admin_path in (
        "/v1/info",
        "/v1/audit/recent",
        "/v1/watchlist/entries",
        "/v1/active-learning/queue",
        "/v1/metrics/summary",
    ):
        denied = client.get(admin_path, headers=op_headers)
        assert denied.status_code == 403
        assert denied.json()["error_code"] == "FORBIDDEN"

    # Admin can access all admin endpoints
    admin_login = client.post("/v1/auth/login", json={"username": "boss", "password": "boss-pw"})
    assert admin_login.status_code == 200
    admin_payload = admin_login.json()
    assert admin_payload["user"]["role"] == "admin"
    admin_headers = {"Authorization": f"Bearer {admin_payload['token']}"}

    assert client.get("/v1/info", headers=admin_headers).status_code == 200
    assert client.get("/v1/audit/recent", headers=admin_headers).status_code == 200
    assert client.get("/v1/watchlist/entries", headers=admin_headers).status_code == 200

    # Logout revokes session
    logout_resp = client.post("/v1/auth/logout", headers=admin_headers)
    assert logout_resp.status_code == 200
    assert logout_resp.json()["logged_out"] is True
    assert client.get("/v1/auth/me", headers=admin_headers).status_code == 401


def test_serving_config_default_auth_credentials() -> None:
    client = AsgiTestClient(create_app(config=ServingConfig()))
    resp = client.post("/v1/auth/login", json={"username": "admin", "password": "admin123"})
    assert resp.status_code == 200
    assert resp.json()["user"]["role"] == "admin"


def test_persistent_sqlite_auth_users_and_sessions(
    tmp_path: Any,
    monkeypatch: Any,
) -> None:
    db_file = tmp_path / "auth_state.db"
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(db_file))

    app1 = create_app()
    c1 = AsgiTestClient(app1)
    admin_login = c1.post("/v1/auth/login", json={"username": "admin", "password": "admin123"})
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    listed = c1.get("/v1/auth/users", headers=admin_headers)
    assert listed.status_code == 200
    assert listed.json()["count"] == 2

    created = c1.post(
        "/v1/auth/users",
        json={
            "username": "kapi_nobetcisi",
            "password": "secret123",
            "role": "operator",
            "display_name": "Kuzey Kapi",
        },
        headers=admin_headers,
    )
    assert created.status_code == 200
    assert created.json()["username"] == "kapi_nobetcisi"
    assert created.json()["is_active"] is True

    # New operator cannot manage users
    op_login = c1.post(
        "/v1/auth/login", json={"username": "kapi_nobetcisi", "password": "secret123"}
    )
    assert op_login.status_code == 200
    op_headers = {"Authorization": f"Bearer {op_login.json()['token']}"}
    assert c1.get("/v1/auth/users", headers=op_headers).status_code == 403

    # Restart simulation: new app instance using same SQLite database preserves users & sessions
    app2 = create_app()
    c2 = AsgiTestClient(app2)
    assert c2.get("/v1/auth/me", headers=admin_headers).status_code == 200
    assert c2.get("/v1/auth/me", headers=op_headers).status_code == 200

    # Password change works and invalidates old password
    pw_changed = c2.post(
        "/v1/auth/users/kapi_nobetcisi/password",
        json={"new_password": "newpass999"},
        headers=admin_headers,
    )
    assert pw_changed.status_code == 200
    assert (
        c2.post(
            "/v1/auth/login", json={"username": "kapi_nobetcisi", "password": "secret123"}
        ).status_code
        == 401
    )
    assert (
        c2.post(
            "/v1/auth/login", json={"username": "kapi_nobetcisi", "password": "newpass999"}
        ).status_code
        == 200
    )

    # Deactivating user revokes their existing session
    deact = c2.post(
        "/v1/auth/users/kapi_nobetcisi/status",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False
    assert c2.get("/v1/auth/me", headers=op_headers).status_code == 401

    # Deleting the last active admin is rejected
    assert c2.request("DELETE", "/v1/auth/users/admin", headers=admin_headers).status_code == 422

    # Delete created operator cleanly
    deleted = c2.request("DELETE", "/v1/auth/users/kapi_nobetcisi", headers=admin_headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
