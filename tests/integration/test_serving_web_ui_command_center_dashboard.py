from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app


def test_serving_web_ui_command_center_dashboard_and_responsive_layout() -> None:
    app = create_app(config=ServingConfig())
    client = AsgiTestClient(app)

    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.text
    for expected in (
        'id="kpiBar"',
        'id="kpiTotalScans"',
        'id="kpiUniquePlates"',
        'id="kpiAvgLatency"',
        'id="kpiCacheRate"',
        'id="kpiWatchlistCount"',
        'id="kpiAlQueued"',
        'id="kpiCountriesCount"',
        'id="runtimeMetricsStrip"',
        'id="clearCacheBtn"',
        'class="kpi-grid"',
        'class="workspace-grid"',
        'class="modules-grid"',
        "@media (max-width: 1024px)",
        "@media (max-width: 900px)",
        "@media (max-width: 600px)",
        "/v1/metrics/summary",
        "/v1/cache/stats",
        "/v1/cache",
    ):
        assert expected in body
