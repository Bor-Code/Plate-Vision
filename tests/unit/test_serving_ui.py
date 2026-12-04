from plate_vision.serving.ui import DEFAULT_UI_COUNTRY_CODES, render_scanner_html


def test_render_scanner_html_contains_expected_endpoints_and_countries() -> None:
    html_text = render_scanner_html(
        title="Custom Scanner",
        version="1.2.3",
        country_codes=("DE", "TR", "GB"),
    )
    assert "<!DOCTYPE html>" in html_text
    assert "<title>Custom Scanner</title>" in html_text
    assert "v1.2.3" in html_text
    assert '<option value="TR" selected>TR</option>' in html_text
    assert '<option value="DE">DE</option>' in html_text
    assert "/v1/predict" in html_text
    assert "/v1/predict/video" in html_text
    assert "/v1/audit/recent" in html_text
    assert "/readyz" in html_text


def test_render_scanner_html_escapes_special_characters_and_uses_defaults() -> None:
    html_text = render_scanner_html(
        title="<script>alert(1)</script>",
        version='1.0"&',
        country_codes=(),
    )
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_text
    assert "&quot;&amp;" in html_text
    for code in DEFAULT_UI_COUNTRY_CODES:
        assert f">{code}</option>" in html_text


def test_render_scanner_html_selects_first_country_when_tr_absent() -> None:
    html_text = render_scanner_html(country_codes=("de", "fr"))
    assert '<option value="DE" selected>DE</option>' in html_text
    assert '<option value="FR">FR</option>' in html_text
