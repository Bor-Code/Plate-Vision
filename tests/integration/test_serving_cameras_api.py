import base64
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from plate_vision.config.schema import ServingConfig
from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.detection.models import DetectionPrediction
from plate_vision.pipeline.runner import PlateVisionPipeline
from plate_vision.pipeline.watchlist import WatchlistCategory
from plate_vision.recognition.decoding import DecodedPlate
from plate_vision.serving.app import AsgiTestClient, create_app


class _FakeCameraDetector:
    def detect(
        self,
        image_bytes: bytes,
        image_width: int,
        image_height: int,
    ) -> list[DetectionPrediction]:
        _ = (image_bytes, image_width, image_height)
        return [
            DetectionPrediction(
                bbox=BoundingBox(x_min=10.0, y_min=10.0, x_max=90.0, y_max=40.0),
                confidence=0.95,
                class_id=0,
            )
        ]


class _FakeCameraRecognizer:
    def __init__(self, plate_text: str) -> None:
        self.plate_text = plate_text

    def recognize(
        self,
        crop_pixels: Sequence[Sequence[int]],
        *,
        use_beam_search: bool = False,
    ) -> DecodedPlate:
        _ = (crop_pixels, use_beam_search)
        return DecodedPlate(text=self.plate_text, confidence=0.93, token_indices=(1, 2))


def test_camera_registry_crud_persistence_and_auto_barrier(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    db_file = tmp_path / "cameras_domain.db"
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(db_file))

    app1 = create_app()
    c1 = AsgiTestClient(app1)

    bad_cam = c1.post(
        "/v1/cameras",
        json={
            "camera_id": "bad1",
            "name": "Bad Scheme",
            "stream_url": "ftp://10.0.0.1/cam",
            "gate_direction": "entry",
        },
    )
    assert bad_cam.status_code == 422

    reg_entry = c1.post(
        "/v1/cameras",
        json={
            "camera_id": "gate-in-1",
            "name": "Kuzey Giris",
            "stream_url": "rtsp://192.168.1.50/stream1",
            "gate_direction": "entry",
            "auto_barrier": True,
            "country_code": "TR",
        },
    )
    assert reg_entry.status_code == 200
    assert reg_entry.json()["camera_id"] == "gate-in-1"

    reg_exit = c1.post(
        "/v1/cameras",
        json={
            "camera_id": "gate-out-1",
            "name": "Guney Cikis",
            "stream_url": "rtsp://192.168.1.51/stream1",
            "gate_direction": "exit",
            "auto_barrier": True,
            "country_code": "TR",
        },
    )
    assert reg_exit.status_code == 200

    reg_mon = c1.post(
        "/v1/cameras",
        json={
            "camera_id": "mon-1",
            "name": "Avlu",
            "stream_url": "http://192.168.1.52/mjpeg",
            "gate_direction": "monitor",
            "auto_barrier": True,
            "country_code": "TR",
        },
    )
    assert reg_mon.status_code == 200

    listed = c1.get("/v1/cameras")
    assert listed.status_code == 200
    assert listed.json()["count"] == 3

    # Persistence check across new app instance
    app2 = create_app()
    c2 = AsgiTestClient(app2)
    assert c2.get("/v1/cameras").json()["count"] == 3

    mon_trig = c2.post(
        "/v1/cameras/mon-1/trigger",
        json={"plate_text": "34ABC123", "timestamp_ms": 1_000_000},
    )
    assert mon_trig.status_code == 200
    assert mon_trig.json()["barrier_action"] == "monitor_only"

    entry_trig = c2.post(
        "/v1/cameras/gate-in-1/trigger",
        json={"plate_text": "34ABC123", "timestamp_ms": 1_000_000},
    )
    assert entry_trig.status_code == 200
    assert entry_trig.json()["barrier_action"] == "opened"
    assert c2.get("/v1/parking/status").json()["occupancy_count"] == 1

    exit_trig = c2.post(
        "/v1/cameras/gate-out-1/trigger",
        json={"plate_text": "34ABC123", "timestamp_ms": 1_060_000},
    )
    assert exit_trig.status_code == 200
    assert exit_trig.json()["barrier_action"] == "opened"
    assert c2.get("/v1/parking/status").json()["occupancy_count"] == 0

    removed = c2.request("DELETE", "/v1/cameras/mon-1")
    assert removed.status_code == 200
    assert removed.json()["removed"] is True


def test_camera_scan_frame_auto_triggers_and_blocks_stolen_plate() -> None:
    pipeline = PlateVisionPipeline(
        detector=_FakeCameraDetector(),
        recognizer=_FakeCameraRecognizer("06VIP999"),
    )
    app = create_app(
        config=ServingConfig(),
        pipeline=pipeline,
    )
    client = AsgiTestClient(app)
    client.post(
        "/v1/cameras",
        json={
            "camera_id": "vip-gate",
            "name": "VIP Kapisi",
            "stream_url": "rtsp://10.0.0.5/live",
            "gate_direction": "entry",
            "auto_barrier": True,
        },
    )
    client.post(
        "/v1/watchlist/entry",
        json={"plate_text": "06VIP999", "country_code": "TR", "category": "blocklist"},
    )
    png_bytes = encode_grayscale_png([[140 for _ in range(160)] for _ in range(80)])
    b64_png = base64.b64encode(png_bytes).decode("ascii")
    scan_resp = client.post(
        "/v1/cameras/vip-gate/scan-frame",
        json={"image_base64": b64_png, "mime_type": "image/png", "timestamp_ms": 2_000_000},
    )
    assert scan_resp.status_code == 200
    body = scan_resp.json()
    assert body["plates"][0]["plate_text"] == "06VIP999"
    assert body["dispatch"]["barrier_action"] == "denied"
    assert WatchlistCategory.BLOCKLIST.value in body["dispatch"]["watchlist_categories"]
