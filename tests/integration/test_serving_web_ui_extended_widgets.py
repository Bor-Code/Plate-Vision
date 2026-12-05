from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app


def test_serving_root_html_exposes_extended_scanner_widgets() -> None:
    app = create_app(config=ServingConfig())
    client = AsgiTestClient(app)

    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.text
    for expected in (
        'id="runtimeInfoBadge"',
        'id="checkQualityBtn"',
        'id="annotateImageBtn"',
        'id="qualityBanner"',
        'id="validatorPlateInput"',
        'id="validatePlateBtn"',
        'id="detectCountryBtn"',
        'id="validatorResult"',
        "/v1/info",
        "/v1/quality/assess",
        "/v1/predict/annotated",
        "/v1/profiles/validate",
        "/v1/profiles/detect",
    ):
        assert expected in body
