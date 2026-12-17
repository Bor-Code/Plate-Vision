from pathlib import Path
from typing import Any

from plate_vision.db import ensure_query_indexes
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.utils.storage import PredictionAuditRecord, SqlitePredictionStore


def test_indexed_sql_queries_filtering_and_pagination(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    domain_db = tmp_path / "idx_domain.db"
    audit_db = tmp_path / "idx_audit.db"
    auth_db = tmp_path / "idx_auth.db"
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(domain_db))
    monkeypatch.setenv("PLATE_VISION_AUDIT_SQLITE_PATH", str(audit_db))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(auth_db))

    store = SqlitePredictionStore(audit_db, max_records=100)
    for idx in range(5):
        store.save(
            PredictionAuditRecord(
                payload_sha256=f"{idx:064x}",
                country_code="DE" if idx == 4 else "TR",
                plate_texts=(f"34IDX{idx:02d}",),
                confidences=(0.95,),
                latency_ms=10.0 + idx,
                cached=False,
                timestamp_epoch_ms=1_700_000_000_000 + idx * 1000,
            )
        )

    client = AsgiTestClient(create_app())
    admin_tok = client.post(
        "/v1/auth/login", json={"username": "admin", "password": "admin123"}
    ).json()["token"]
    op_tok = client.post(
        "/v1/auth/login", json={"username": "operator", "password": "operator123"}
    ).json()["token"]
    admin_headers = {"Authorization": f"Bearer {admin_tok}"}
    op_headers = {"Authorization": f"Bearer {op_tok}"}

    # Verify SQLite indexes exist on created tables
    for idx in range(5):
        assert (
            client.post(
                "/v1/parking/entry",
                json={
                    "plate_text": f"34TK{idx:03d}",
                    "country_code": "TR",
                    "timestamp_ms": 1_700_100_000_000 + idx * 1000,
                },
                headers=op_headers,
            ).status_code
            == 200
        )
    created_indexes = ensure_query_indexes(domain_db_path=domain_db, audit_db_path=audit_db)
    assert "idx_tickets_plate_status" in created_indexes
    assert "idx_prediction_audit_country_ts" in created_indexes

    # Audit paginated SQL query is admin-only
    assert client.get("/v1/admin/db/query/audit", headers=op_headers).status_code == 403
    p1 = client.get(
        "/v1/admin/db/query/audit?country_code=TR&page=1&page_size=2",
        headers=admin_headers,
    )
    assert p1.status_code == 200
    assert p1.json()["meta"]["total_items"] == 4
    assert p1.json()["meta"]["total_pages"] == 2
    assert p1.json()["meta"]["has_next"] is True
    assert len(p1.json()["records"]) == 2

    # Ticket paginated SQL query is operator-accessible
    t_page = client.get(
        "/v1/db/query/tickets?status=active&page=2&page_size=2",
        headers=op_headers,
    )
    assert t_page.status_code == 200
    assert t_page.json()["meta"]["total_items"] == 5
    assert t_page.json()["meta"]["has_prev"] is True
    assert len(t_page.json()["tickets"]) == 2

    # Incidents paginated SQL query with severity filter
    assert (
        client.post(
            "/v1/incidents",
            json={
                "plate_text": "34IDX01",
                "severity": "critical",
                "description": "Critical gate alarm",
            },
            headers=op_headers,
        ).status_code
        == 200
    )
    inc_page = client.get(
        "/v1/db/query/incidents?severity=critical&page=1&page_size=10",
        headers=op_headers,
    )
    assert inc_page.status_code == 200
    assert inc_page.json()["meta"]["total_items"] == 1
