from pathlib import Path

from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.auth import SessionManager


def test_auth_self_password_change_and_sqlite_persistence(tmp_path: Path) -> None:
    db_path = tmp_path / "auth.db"
    cfg = ServingConfig(auth_sqlite_path=db_path)
    app = create_app(config=cfg)
    client = AsgiTestClient(app)

    unauth = client.post(
        "/v1/auth/me/password",
        json={"current_password": "operator123", "new_password": "newpass99"},
    )
    assert unauth.status_code == 401

    login_resp = client.post(
        "/v1/auth/login",
        json={"username": "operator", "password": "operator123"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["token"]

    wrong_cur = client.post(
        "/v1/auth/me/password",
        json={"current_password": "wrong", "new_password": "newpass99"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert wrong_cur.status_code == 422

    changed = client.post(
        "/v1/auth/me/password",
        json={"current_password": "operator123", "new_password": "newpass99"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert changed.status_code == 200
    assert changed.json()["username"] == "operator"

    old_login = client.post(
        "/v1/auth/login",
        json={"username": "operator", "password": "operator123"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/v1/auth/login",
        json={"username": "operator", "password": "newpass99"},
    )
    assert new_login.status_code == 200

    reloaded = SessionManager(
        admin_username=cfg.admin_username,
        admin_password=cfg.admin_password,
        operator_username=cfg.operator_username,
        operator_password=cfg.operator_password,
        db_path=db_path,
    )
    assert reloaded.authenticate("operator", "newpass99") is not None
