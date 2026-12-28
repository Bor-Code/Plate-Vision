from plate_vision.serving.ui import render_scanner_html


def test_themes_dark_mode_high_contrast_and_mobile_bottom_nav() -> None:
    html_text = render_scanner_html()
    for expected in (
        'html[data-accent="amber"]',
        'html[data-accent="rose"]',
        "swatch-dot",
        'id="mobileBottomNav"',
        'id="mobileBottomMenuBtn"',
        'html[data-theme="dark"] .action-toolbar',
        'html[data-theme="dark"] .audit-item',
        'html[data-theme="dark"] .topbar-site-select',
        'html[data-theme="high-contrast"] .mobile-bottom-nav',
        "@media (max-width: 1024px)",
        "@media (max-width: 900px)",
        "@media (max-width: 600px)",
    ):
        assert expected in html_text
    assert "onclick=" not in html_text
