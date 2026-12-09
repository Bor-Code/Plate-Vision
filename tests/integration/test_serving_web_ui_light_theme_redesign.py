from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app


def test_serving_web_ui_light_corporate_theme_and_workspace_tabs() -> None:
    app = create_app(config=ServingConfig())
    client = AsgiTestClient(app)

    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.text
    for expected in (
        "--bg: #dfe5ee;",
        "--header-bg: #0f172a;",
        "--surface: #ffffff;",
        'class="view-nav"',
        'data-view="scannerView"',
        'data-view="operationsView"',
        'id="scannerView"',
        'id="operationsView"',
        'id="scanSummaryPill"',
        'id="canvasPlaceholder"',
        ".plate-visual",
        ".plate-eu-band",
        'details class="tools-drawer"',
        '<details class="json-drawer">',
    ):
        assert expected in body
    assert '<details class="json-drawer" open>' not in body
