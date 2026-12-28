from plate_vision.serving.ui import render_scanner_html


def test_unified_design_system_tokens_and_motion() -> None:
    html_text = render_scanner_html()
    for expected in (
        "--bg: #dfe5ee;",
        "--header-bg: #0f172a;",
        "--surface: #ffffff;",
        "--radius-sm: 8px;",
        "--radius-md: 12px;",
        "--radius-lg: 16px;",
        "--shadow-hover:",
        "--ring-accent:",
        "@keyframes pvFadeSlideIn",
        "prefers-reduced-motion: reduce",
        ".badge-ok",
        ".badge-warn",
        ".badge-err",
        ".badge-info",
    ):
        assert expected in html_text
    assert "onclick=" not in html_text
