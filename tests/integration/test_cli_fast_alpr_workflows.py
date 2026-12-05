import json
from pathlib import Path
from types import SimpleNamespace

from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline import FastAlprConfig, FastAlprPipeline
from plate_vision.pipeline.cli import run_predict_cli
from plate_vision.video.cli import run_predict_video_cli


class _FakeBgr:
    def __init__(self, height: int, width: int) -> None:
        self.shape = (height, width, 3)


def _fake_fast_alpr_pipeline() -> FastAlprPipeline:
    class _FakeEngine:
        def predict(self, image: object) -> list[object]:
            _ = image
            return [
                SimpleNamespace(
                    detection=SimpleNamespace(
                        confidence=0.9,
                        bounding_box=SimpleNamespace(x1=12.0, y1=10.0, x2=100.0, y2=36.0),
                    ),
                    ocr=SimpleNamespace(text="34SVS06", confidence=[0.98, 0.99]),
                )
            ]

    return FastAlprPipeline(
        config=FastAlprConfig(country_code="TR"),
        alpr_engine=_FakeEngine(),
        image_decoder=lambda _raw: _FakeBgr(48, 120),
    )


def test_predict_plate_and_video_clis_run_with_fast_alpr_pipeline(tmp_path: Path) -> None:
    png_bytes = encode_grayscale_png([[140 for _ in range(120)] for _ in range(48)])
    frame_a = tmp_path / "frame_001.png"
    frame_b = tmp_path / "frame_002.png"
    frame_a.write_bytes(png_bytes)
    frame_b.write_bytes(png_bytes)

    override = _fake_fast_alpr_pipeline()
    plate_out = tmp_path / "plate_fast.json"
    plate_records = run_predict_cli(
        [
            "--backend",
            "fast_alpr",
            "--image",
            str(frame_a),
            "--country-code",
            "TR",
            "--output-json",
            str(plate_out),
        ],
        pipeline_override=override,
    )
    assert len(plate_records) == 1
    assert plate_records[0]["result"]["plates"][0]["plate_text"] == "34SVS06"

    video_out = tmp_path / "video_fast.json"
    video_report = run_predict_video_cli(
        [
            "--backend",
            "fast_alpr",
            "--frame",
            str(frame_a),
            "--frame",
            str(frame_b),
            "--country-code",
            "TR",
            "--output-json",
            str(video_out),
        ],
        pipeline_override=override,
    )
    assert video_report["backend"] == "fast_alpr"
    assert video_report["frames_processed"] == 2
    assert video_report["final_tracks"][0]["consensus_text"] == "34SVS06"
    saved = json.loads(video_out.read_text(encoding="utf-8"))
    assert saved["backend"] == "fast_alpr"
