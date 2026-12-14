import base64
import json
from typing import TYPE_CHECKING

from plate_vision.config.schema import ServingConfig
from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline.runner import PipelineInferenceResult, PlatePredictionResult
from plate_vision.pipeline.watchlist import (
    WatchlistCategory,
    WatchlistEntry,
    WatchlistMatcher,
)
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.events import RealtimeEventHub

if TYPE_CHECKING:
    from plate_vision.utils.storage import PredictionCache, PredictionStorageProtocol


class _StubRealtimePipeline:
    def __init__(self, plate_text: str) -> None:
        self.country_code = "TR"
        self.cache: PredictionCache[PipelineInferenceResult] | None = None
        self.storage: PredictionStorageProtocol | None = None
        self._plate_text = plate_text

    def predict_bytes(self, image_bytes: bytes) -> PipelineInferenceResult:
        _ = image_bytes
        return PipelineInferenceResult(
            plates=(
                PlatePredictionResult(
                    bbox=BoundingBox(x_min=10.0, y_min=8.0, x_max=90.0, y_max=30.0),
                    raw_text=self._plate_text,
                    plate_text=self._plate_text,
                    country_code="TR",
                    detection_confidence=0.95,
                    recognition_confidence=0.95,
                    combined_confidence=0.9025,
                    is_valid_format=True,
                    was_corrected=False,
                ),
            ),
            image_width=120,
            image_height=48,
            latency_ms=2.0,
        )


def test_realtime_event_hub_ring_buffer_and_sse_formatting() -> None:
    hub = RealtimeEventHub(max_history=2)
    e1 = hub.publish(event_type="scan", summary="first", plate_text="34AAA01")
    e2 = hub.publish(event_type="scan", summary="second", plate_text="34AAA02")
    e3 = hub.publish(event_type="scan", summary="third", plate_text="34AAA03")

    assert e1.event_id == 1
    assert hub.last_event_id == 3
    recent = hub.recent(after_id=0, limit=10)
    assert [ev.event_id for ev in recent] == [e2.event_id, e3.event_id]

    sse_text = hub.format_sse(e3)
    assert f"id: {e3.event_id}\n" in sse_text
    assert "event: scan\n" in sse_text
    assert '"plate_text":"34AAA03"' in sse_text


def test_serving_realtime_events_recent_and_sse_stream() -> None:
    watchlist = WatchlistMatcher(
        entries=(
            WatchlistEntry(
                plate_text="34ALR99",
                country_code="TR",
                category=WatchlistCategory.STOLEN,
                note="stolen test",
            ),
        )
    )
    app = create_app(
        config=ServingConfig(),
        pipeline=_StubRealtimePipeline("34ALR99"),
        watchlist=watchlist,
    )
    client = AsgiTestClient(app)

    png_bytes = encode_grayscale_png([[128 for _ in range(120)] for _ in range(48)])
    b64 = base64.b64encode(png_bytes).decode("ascii")
    pred_resp = client.post("/v1/predict", json={"image_base64": b64, "mime_type": "image/png"})
    assert pred_resp.status_code == 200

    entry_resp = client.post(
        "/v1/parking/entry",
        json={"plate_text": "34EV100", "country_code": "TR", "timestamp_ms": 1_700_000_000_000},
    )
    assert entry_resp.status_code == 200

    recent_resp = client.get("/v1/events/recent?limit=10")
    assert recent_resp.status_code == 200
    recent_data = recent_resp.json()
    assert recent_data["count"] >= 3
    event_types = [ev["event_type"] for ev in recent_data["events"]]
    assert "watchlist_hit" in event_types
    assert "scan" in event_types
    assert "parking_entry" in event_types

    sse_resp = client.get("/v1/events/stream?after_id=0&max_events=2")
    assert sse_resp.status_code == 200
    assert "text/event-stream" in sse_resp.headers["content-type"]
    data_lines = [line for line in sse_resp.text.splitlines() if line.startswith("data:")]
    assert len(data_lines) == 2
    first_payload = json.loads(data_lines[0].removeprefix("data:").strip())
    assert first_payload["event_id"] >= 1
    assert "summary" in first_payload
