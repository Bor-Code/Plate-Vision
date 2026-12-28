from plate_vision.serving.ui import render_scanner_html


def test_glassmorphism_topbar_and_unified_search_bar() -> None:
    html_text = render_scanner_html()
    for expected in (
        'id="topbarSectionCrumb"',
        'class="topbar-site-select"',
        'class="topbar-search-cluster"',
        'class="topbar-status-cluster"',
        'class="topbar-actions-cluster"',
        'class="kbd-chip"',
        "backdrop-filter: blur(12px);",
        "stream-online",
    ):
        assert expected in html_text
    assert "rgba(255,255,255,0.08)" not in html_text
    assert "onclick=" not in html_text
