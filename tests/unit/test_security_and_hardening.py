from pathlib import Path

import pytest

from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.metrics import PrometheusMetricsRegistry
from plate_vision.serving.security import SlidingWindowRateLimiter, resolve_safe_export_path
from plate_vision.serving.ui import render_scanner_html
from plate_vision.serving.webhooks import (
    AlertEventType,
    InMemoryWebhookTransport,
    WebhookAlertDispatcher,
    WebhookAlertEvent,
)
from plate_vision.utils.exceptions import InvalidInputError


def test_resolve_safe_export_path_allows_contained_and_blocks_traversal(tmp_path: Path) -> None:
    rel_resolved = resolve_safe_export_path("nested/manifest.jsonl", tmp_path)
    assert rel_resolved == (tmp_path / "nested" / "manifest.jsonl").resolve()

    abs_inside = tmp_path / "inside.jsonl"
    assert resolve_safe_export_path(abs_inside, tmp_path) == abs_inside.resolve()

    with pytest.raises(InvalidInputError):
        resolve_safe_export_path("../escape.jsonl", tmp_path)

    with pytest.raises(InvalidInputError):
        resolve_safe_export_path(tmp_path.parent / "outside.jsonl", tmp_path)

    with pytest.raises(InvalidInputError):
        resolve_safe_export_path("bad\x00path.jsonl", tmp_path)


def test_rate_limiter_evicts_old_clients_when_full() -> None:
    limiter = SlidingWindowRateLimiter(
        max_requests_per_window=5,
        window_seconds=10.0,
        max_clients=2,
    )
    limiter.check("client-1", now=1.0)
    limiter.check("client-2", now=2.0)
    limiter.check("client-3", now=3.0)
    assert len(limiter._history) == 2
    assert "client-1" not in limiter._history


def test_webhook_dispatcher_bounds_history_and_dead_letters() -> None:
    transport = InMemoryWebhookTransport(status_codes=(500,))
    dispatcher = WebhookAlertDispatcher(
        "https://example.invalid/hook",
        "secret-key",
        transport=transport,
        max_retries=0,
        max_history=2,
        max_dead_letters=2,
    )
    for idx in range(4):
        dispatcher.dispatch(
            WebhookAlertEvent(
                event_id=f"evt-{idx}",
                event_type=AlertEventType.WATCHLIST_HIT,
                timestamp_epoch_ms=1000 + idx,
                country_code="TR",
                plate_text="34ABC123",
            )
        )
    assert len(dispatcher.delivery_history) == 2
    assert [item.event_id for item in dispatcher.delivery_history] == ["evt-2", "evt-3"]
    assert len(dispatcher.dead_letter_queue) == 2
    assert [item.event_id for item in dispatcher.dead_letter_queue] == ["evt-2", "evt-3"]


def test_prometheus_metrics_headers_escaping_and_cardinality_cap() -> None:
    registry = PrometheusMetricsRegistry(max_route_labels=2)
    registry.record_request('/v1/a"b\\c\nd', 200, latency_ms=5.0)
    registry.record_request("/v1/b", 200, latency_ms=5.0)
    registry.record_request("/v1/c", 200, latency_ms=5.0)
    registry.record_error('ERR"1')

    text = registry.render_prometheus_text()
    assert "# HELP plate_vision_http_requests_total" in text
    assert "# TYPE plate_vision_http_requests_total counter" in text
    assert "# TYPE plate_vision_inference_latency_ms histogram" in text
    assert 'route="/v1/a\\"b\\\\c\\nd"' in text
    assert 'route="__other__"' in text
    assert 'error_code="ERR\\"1"' in text


def test_create_app_reads_serving_env_api_keys_and_nested_settings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("PLATE_VISION_SERVING__API_KEYS", "nested-key-1,nested-key-2")
    monkeypatch.setenv("PLATE_VISION_SERVING__ACTIVE_LEARNING_EXPORT_DIR", str(tmp_path))
    monkeypatch.setenv("PLATE_VISION_SERVING__DETECTOR_ONNX_PATH", str(tmp_path / "det.onnx"))

    client = AsgiTestClient(create_app())
    assert client.get("/").status_code == 200
    assert client.get("/v1/info").status_code == 401
    assert client.get("/v1/info", headers={"X-API-Key": "nested-key-2"}).status_code == 200

    monkeypatch.delenv("PLATE_VISION_SERVING__API_KEYS")
    monkeypatch.setenv("PLATE_VISION_API_KEYS", "flat-key")
    flat_client = AsgiTestClient(create_app())
    assert flat_client.get("/v1/info").status_code == 401
    assert flat_client.get("/v1/info", headers={"X-API-Key": "flat-key"}).status_code == 200


def test_scanner_html_uses_escape_html_for_dynamic_lists() -> None:
    html_text = render_scanner_html()
    assert "function escapeHtml(" in html_text
    assert "function getApiHeaders(" in html_text
    assert "escapeHtml(e.plate_text)" in html_text
    assert "escapeHtml(e.note)" in html_text
    assert "onclick=" not in html_text
