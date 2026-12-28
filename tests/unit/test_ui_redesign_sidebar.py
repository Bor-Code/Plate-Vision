from plate_vision.serving.ui import render_scanner_html


def test_sidebar_accordion_groups_and_pinned_favorites() -> None:
    html_text = render_scanner_html()
    for expected in (
        'id="sidebarPinnedWrap"',
        'id="sidebarPinnedList"',
        'class="sidebar-group"',
        'data-group-id="anpr"',
        'data-group-id="facility"',
        'data-group-id="commerce"',
        'data-group-id="campus"',
        'data-group-id="admin"',
        'class="sidebar-section-toggle"',
        'class="sidebar-group-count"',
        "pv_sidebar_groups",
        "pv_sidebar_pins",
        "sidebar-pin-btn",
        "sidebar-pinned-chip",
    ):
        assert expected in html_text
    assert "onclick=" not in html_text
