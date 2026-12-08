from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app


def test_serving_web_ui_exposes_active_learning_and_audit_controls() -> None:
    app = create_app(config=ServingConfig())
    client = AsgiTestClient(app)

    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.text
    for expected in (
        'id="downloadServerCsvBtn"',
        'id="pruneAuditBtn"',
        'id="alQueueSummary"',
        'id="alQueueList"',
        'id="refreshAlBtn"',
        'id="clearAlBtn"',
        "/v1/audit/export.csv",
        "/v1/audit/prune",
        "/v1/active-learning/queue",
    ):
        assert expected in body
