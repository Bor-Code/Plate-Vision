from plate_vision.serving.ui import render_scanner_html


def test_command_center_dashboard_radial_gauge_and_quick_links() -> None:
    html_text = render_scanner_html()
    for expected in (
        'id="heroGaugeArc"',
        'id="heroGaugePct"',
        'id="heroGaugeDetail"',
        'id="heroSystemClock"',
        'id="kpiOccupancyBarFill"',
        'class="quick-nav-icon',
        'data-nav="slot-map"',
        'data-nav="ev-charging"',
        'data-nav="retrieval"',
        'data-nav="deliveries"',
        "updateHeroSystemClock",
    ):
        assert expected in html_text
    assert "onclick=" not in html_text
