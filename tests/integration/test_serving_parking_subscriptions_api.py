from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app


def test_parking_subscriptions_persistence_and_billing(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    domain_db = tmp_path / "subs_domain.db"
    auth_db = tmp_path / "subs_auth.db"
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(domain_db))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(auth_db))

    app1 = create_app()
    c1 = AsgiTestClient(app1)
    admin_tok = c1.post(
        "/v1/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["token"]
    op_tok = c1.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    admin_headers = {"Authorization": f"Bearer {admin_tok}"}
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    t_now = 1_700_000_000_000
    t_future = t_now + 86_400_000

    # Operator forbidden from creating/deleting subscriptions
    assert (
        c1.post(
            "/v1/parking/subscriptions",
            json={"plate_text": "34ABN100", "valid_until_epoch_ms": t_future},
            headers=op_headers,
        ).status_code
        == 403
    )

    created = c1.post(
        "/v1/parking/subscriptions",
        json={
            "plate_text": "34ABN100",
            "country_code": "TR",
            "holder_name": "Ahmet Yilmaz",
            "plan_name": "monthly",
            "valid_until_epoch_ms": t_future,
            "free_parking": True,
        },
        headers=admin_headers,
    )
    assert created.status_code == 200
    assert created.json()["plate_text"] == "34ABN100"

    # Restart persistence check
    app2 = create_app()
    c2 = AsgiTestClient(app2)
    listed = c2.get("/v1/parking/subscriptions", headers=admin_headers)
    assert listed.status_code == 200
    assert listed.json()["count"] == 1

    # Active subscriber gets free VIP parking (0.0 TRY even after 2 hours)
    ent1 = c2.post(
        "/v1/parking/entry",
        json={"plate_text": "34ABN100", "country_code": "TR", "timestamp_ms": t_now},
        headers=op_headers,
    )
    assert ent1.status_code == 200
    assert ent1.json()["session"]["is_vip"] is True
    ex1 = c2.post(
        "/v1/parking/exit",
        json={
            "plate_text": "34ABN100",
            "country_code": "TR",
            "timestamp_ms": t_now + 2 * 3_600_000,
        },
        headers=op_headers,
    )
    assert ex1.status_code == 200
    assert ex1.json()["session"]["fee_amount"] == 0.0

    # After subscription expiry, normal billing applies
    t_after_exp = t_future + 10_000
    ent2 = c2.post(
        "/v1/parking/entry",
        json={"plate_text": "34ABN100", "country_code": "TR", "timestamp_ms": t_after_exp},
        headers=op_headers,
    )
    assert ent2.status_code == 200
    assert ent2.json()["session"]["is_vip"] is False
    ex2 = c2.post(
        "/v1/parking/exit",
        json={
            "plate_text": "34ABN100",
            "country_code": "TR",
            "timestamp_ms": t_after_exp + 2 * 3_600_000,
        },
        headers=op_headers,
    )
    assert ex2.status_code == 200
    assert ex2.json()["session"]["fee_amount"] > 0.0

    # Delete subscription
    assert (
        c2.request(
            "DELETE",
            "/v1/parking/subscriptions?plate_text=34ABN100&country_code=TR",
            headers=op_headers,
        ).status_code
        == 403
    )
    deleted = c2.request(
        "DELETE",
        "/v1/parking/subscriptions?plate_text=34ABN100&country_code=TR",
        headers=admin_headers,
    )
    assert deleted.status_code == 200
    assert deleted.json()["removed"] is True
    assert c2.get("/v1/parking/subscriptions", headers=admin_headers).json()["count"] == 0
