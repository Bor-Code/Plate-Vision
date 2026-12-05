from plate_vision.serving import resolve_cors_origin, verify_client_ip


def test_verify_client_ip_allowlist_rules() -> None:
    assert verify_client_ip("10.0.0.5", ()) is True
    assert verify_client_ip("10.0.0.5", ("   ",)) is True
    assert verify_client_ip("10.0.0.5", ("*",)) is True
    assert verify_client_ip("10.0.0.5", ("127.0.0.1", " 10.0.0.5 ")) is True
    assert verify_client_ip("10.0.0.5", ("127.0.0.1", "192.168.1.1")) is False
    assert verify_client_ip("", ("127.0.0.1",)) is False


def test_resolve_cors_origin_matching() -> None:
    assert resolve_cors_origin("https://app.example.com", ()) is None
    assert resolve_cors_origin(None, ("https://app.example.com",)) is None
    assert resolve_cors_origin("   ", ("https://app.example.com",)) is None
    assert resolve_cors_origin("https://app.example.com", ("*",)) == "*"
    assert (
        resolve_cors_origin(
            "https://app.example.com",
            ("https://admin.example.com", " https://app.example.com "),
        )
        == "https://app.example.com"
    )
    assert (
        resolve_cors_origin(
            "https://evil.example.com",
            ("https://app.example.com",),
        )
        is None
    )
