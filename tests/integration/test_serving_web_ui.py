from plate_vision.config.schema import ServingConfig
from plate_vision.serving import AsgiTestClient, create_app


def test_serving_root_returns_scanner_html_and_records_metrics() -> None:
    app = create_app(config=ServingConfig())
    client = AsgiTestClient(app)

    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    body = response.text
    assert "Plate-Vision Scanner" in body
    assert "/v1/predict" in body
    assert "/v1/predict/video" in body
    assert '<option value="TR" selected>TR</option>' in body

    metrics_resp = client.get("/metrics")
    assert metrics_resp.status_code == 200
    assert 'plate_vision_http_requests_total{route="/",status="200"} 1' in metrics_resp.text
