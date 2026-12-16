from pathlib import Path
from typing import Any

from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.tickets import ParkingTicketManager, render_ticket_qr_svg


def test_qr_svg_is_deterministic_and_ticket_store_persists(tmp_path: Path) -> None:
    svg1 = render_ticket_qr_svg("PV-34ABC1-ABCDEF")
    svg2 = render_ticket_qr_svg("PV-34ABC1-ABCDEF")
    svg3 = render_ticket_qr_svg("PV-34XYZ9-123456")
    assert svg1.startswith("<svg")
    assert svg1 == svg2
    assert svg1 != svg3

    db_file = tmp_path / "tickets.db"
    m1 = ParkingTicketManager(db_path=db_file)
    t1 = m1.issue_ticket(
        plate_text="34QR101",
        country_code="TR",
        zone_id="A1",
        issued_epoch_ms=1_700_000_000_000,
    )
    assert t1.status == "active"

    m2 = ParkingTicketManager(db_path=db_file)
    loaded = m2.get_ticket(t1.ticket_code)
    assert loaded.plate_text == "34QR101"
    assert loaded.zone_id == "A1"


def test_serving_qr_tickets_lifecycle_api_for_operator(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "qr_domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "qr_auth.db"))

    client = AsgiTestClient(create_app())
    op_tok = client.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    entry_ts = 1_700_200_000_000
    exit_ts = entry_ts + 7_200_000
    assert (
        client.post(
            "/v1/parking/entry",
            json={"plate_text": "34TIK101", "country_code": "TR", "timestamp_ms": entry_ts},
            headers=op_headers,
        ).status_code
        == 200
    )

    listed = client.get("/v1/parking/tickets", headers=op_headers)
    assert listed.status_code == 200
    assert listed.json()["count"] == 1
    code = listed.json()["tickets"][0]["ticket_code"]
    assert code.startswith("PV-")

    detail = client.get(f"/v1/parking/tickets/{code}", headers=op_headers)
    assert detail.status_code == 200
    assert "<svg" in detail.json()["qr_svg"]
    assert detail.json()["ticket"]["status"] == "active"

    assert client.get("/v1/parking/tickets/PV-MISSING-000", headers=op_headers).status_code == 422

    checkout = client.post(
        f"/v1/parking/tickets/{code}/checkout",
        json={"timestamp_ms": exit_ts},
        headers=op_headers,
    )
    assert checkout.status_code == 200
    body = checkout.json()
    assert body["ticket"]["status"] == "closed"
    assert body["ticket"]["fee_amount"] > 0.0
    assert body["decision"]["open_barrier"] is True
    assert "<svg" in body["qr_svg"]
