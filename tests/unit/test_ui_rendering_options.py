from plate_vision.serving.ui import DEFAULT_UI_COUNTRY_CODES, render_scanner_html


def test_render_scanner_html_escaping_and_custom_countries() -> None:
    assert "TR" in DEFAULT_UI_COUNTRY_CODES
    html_text = render_scanner_html(
        title="Custom <Scanner>",
        version="1.2.3&beta",
        country_codes=("tr", "DE", " "),
    )
    assert "Custom &lt;Scanner&gt;" in html_text
    assert "v1.2.3&amp;beta" in html_text
    assert '<option value="TR" selected>TR</option>' in html_text
    assert '<option value="DE">DE</option>' in html_text
    assert 'id="runtimeInfoBadge"' in html_text
    assert 'id="checkQualityBtn"' in html_text
    assert 'id="annotateImageBtn"' in html_text
    assert 'id="qualityBanner"' in html_text
    assert 'id="validatorPlateInput"' in html_text
    assert 'id="validatePlateBtn"' in html_text
    assert 'id="detectCountryBtn"' in html_text
    assert "/v1/info" in html_text
    assert "/v1/quality/assess" in html_text
    assert "/v1/predict/annotated" in html_text
    assert "/v1/profiles/validate" in html_text
    assert "/v1/profiles/detect" in html_text
