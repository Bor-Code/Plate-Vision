from plate_vision.serving.ui import render_scanner_html


def test_split_screen_login_showcase_and_password_toggle() -> None:
    html_text = render_scanner_html()
    for expected in (
        "auth-split-card",
        "auth-showcase-panel",
        "auth-plate-preview",
        'id="toggleLoginPwdBtn"',
        "authScanBeam",
        'id="loginForm"',
        'id="fillAdminDemoBtn"',
        'id="fillOperatorDemoBtn"',
        "@media (max-width: 760px)",
    ):
        assert expected in html_text
    assert "onclick=" not in html_text
