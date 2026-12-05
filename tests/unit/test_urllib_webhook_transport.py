import email.message
import io
import urllib.error
import urllib.request

import pytest

from plate_vision.serving.webhooks import (
    AlertEventType,
    UrllibWebhookTransport,
    WebhookAlertDispatcher,
    WebhookAlertEvent,
    verify_hmac_sha256_signature,
)
from plate_vision.utils.exceptions import ConfigurationError, DataIOError


class _FakeHttpResponse:
    def __init__(self, status: int) -> None:
        self.status = status
        self.closed = False

    def close(self) -> None:
        self.closed = True


def _sample_event(event_id: str = "evt-http-1") -> WebhookAlertEvent:
    return WebhookAlertEvent(
        event_id=event_id,
        event_type=AlertEventType.WATCHLIST_HIT,
        timestamp_epoch_ms=1700000001000,
        country_code="TR",
        plate_text="34HTTP01",
        payload={"category": "stolen"},
    )


def test_urllib_webhook_transport_success_and_validation() -> None:
    with pytest.raises(ConfigurationError):
        UrllibWebhookTransport(timeout_seconds=0.0)

    captured: list[tuple[urllib.request.Request, float]] = []
    fake_resp = _FakeHttpResponse(202)

    def _opener(req: urllib.request.Request, timeout: float) -> _FakeHttpResponse:
        captured.append((req, timeout))
        return fake_resp

    transport = UrllibWebhookTransport(timeout_seconds=3.5, opener=_opener)
    dispatcher = WebhookAlertDispatcher(
        "https://alerts.example/hook",
        "http-secret",
        transport=transport,
    )
    record = dispatcher.dispatch(_sample_event())

    assert record.delivered is True
    assert record.status_code == 202
    assert fake_resp.closed is True
    req, timeout = captured[0]
    assert timeout == 3.5
    assert req.get_method() == "POST"
    assert isinstance(req.data, bytes)
    sig = req.headers.get("X-platevision-signature", "")
    assert verify_hmac_sha256_signature("http-secret", req.data, sig)


def test_urllib_webhook_transport_http_error_and_network_error_retries() -> None:
    def _http_error_opener(req: urllib.request.Request, timeout: float) -> _FakeHttpResponse:
        _ = timeout
        raise urllib.error.HTTPError(
            req.full_url,
            503,
            "Service Unavailable",
            email.message.Message(),
            io.BytesIO(b"unavailable"),
        )

    http_err_transport = UrllibWebhookTransport(opener=_http_error_opener)
    dispatcher_http = WebhookAlertDispatcher(
        "https://alerts.example/hook",
        "http-secret",
        transport=http_err_transport,
        max_retries=1,
    )
    http_record = dispatcher_http.dispatch(_sample_event("evt-503"))
    assert http_record.delivered is False
    assert http_record.attempts == 2
    assert http_record.status_code == 503
    assert len(dispatcher_http.dead_letter_queue) == 1

    def _url_error_opener(req: urllib.request.Request, timeout: float) -> _FakeHttpResponse:
        _ = (req, timeout)
        raise urllib.error.URLError("connection refused")

    url_err_transport = UrllibWebhookTransport(opener=_url_error_opener)
    with pytest.raises(DataIOError):
        url_err_transport.send("https://alerts.example/hook", b"{}", {})

    dispatcher_net = WebhookAlertDispatcher(
        "https://alerts.example/hook",
        "http-secret",
        transport=url_err_transport,
        max_retries=1,
    )
    net_record = dispatcher_net.dispatch(_sample_event("evt-net"))
    assert net_record.delivered is False
    assert net_record.attempts == 2
    assert net_record.status_code is None
    assert len(dispatcher_net.dead_letter_queue) == 1
