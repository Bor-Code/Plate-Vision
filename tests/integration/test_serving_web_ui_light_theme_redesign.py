from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app


def test_serving_web_ui_light_corporate_theme_and_workspace_tabs() -> None:
    app = create_app(config=ServingConfig())
    client = AsgiTestClient(app)

    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.text
    for expected in (
        "--bg: #f7f8fa;",
        "--surface: #ffffff;",
        'class="view-nav"',
        'data-view="scannerView"',
        'data-view="operationsView"',
        'data-view="toolsView"',
        'id="scannerView"',
        'id="operationsView"',
        'id="toolsView"',
        ".plate-visual",
        ".plate-eu-band",
        'details class="tools-drawer"',
        '<details class="json-drawer">',
    ):
        assert expected in body
    assert '<details class="json-drawer" open>' not in body
