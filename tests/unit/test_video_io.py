import importlib
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.utils.exceptions import DataIOError, InvalidInputError
from plate_vision.video import (
    OpenCvVideoDecoder,
    VideoFrameInput,
    VideoFrameSampleConfig,
    VideoSourceMetadata,
    load_video_frames,
)


class _StubDecoder:
    def decode_frames(
        self,
        video_path: Path,
        config: VideoFrameSampleConfig,
    ) -> tuple[list[VideoFrameInput], VideoSourceMetadata]:
        png = encode_grayscale_png([[128 for _ in range(32)] for _ in range(16)])
        frames = [
            VideoFrameInput(frame_index=0, timestamp_ms=0.0, image_bytes=png),
            VideoFrameInput(frame_index=2, timestamp_ms=80.0, image_bytes=png),
        ][: config.max_frames]
        meta = VideoSourceMetadata(
            source_path=str(video_path),
            is_video_file=True,
            fps=25.0,
            total_frames_read=4,
            sampled_frames=len(frames),
        )
        return frames, meta


def _make_fake_cv2(*, opened: bool = True, fail_encode: bool = False) -> SimpleNamespace:
    state = {"reads": 0}

    def _read() -> tuple[bool, Any]:
        if state["reads"] < 3:
            state["reads"] += 1
            return True, f"frame_{state['reads']}"
        return False, None

    def _get(prop: int) -> float:
        _ = prop
        return 30.0

    def _capture(path: str) -> SimpleNamespace:
        _ = path
        return SimpleNamespace(
            isOpened=lambda: opened,
            get=_get,
            read=_read,
            release=lambda: None,
        )

    def _imencode(ext: str, frame: Any) -> tuple[bool, SimpleNamespace]:
        _ = (ext, frame)
        if fail_encode:
            return False, SimpleNamespace(tobytes=lambda: b"")
        return True, SimpleNamespace(tobytes=lambda: b"pngdata")

    return SimpleNamespace(
        CAP_PROP_FPS=5,
        VideoCapture=_capture,
        imencode=_imencode,
    )


def test_load_video_frames_from_directory_with_stride_and_limit(tmp_path: Path) -> None:
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True)
    png = encode_grayscale_png([[140 for _ in range(40)] for _ in range(20)])
    for i in range(5):
        (frames_dir / f"f_{i:02d}.png").write_bytes(png)

    cfg = VideoFrameSampleConfig(frame_stride=2, max_frames=2, fallback_fps=20.0)
    frames, meta = load_video_frames(frames_dir, cfg)
    assert meta.is_video_file is False
    assert meta.total_frames_read == 5
    assert meta.sampled_frames == 2
    assert [f.frame_index for f in frames] == [0, 2]
    assert frames[1].timestamp_ms == 100.0


def test_load_video_frames_from_video_file_with_custom_decoder(tmp_path: Path) -> None:
    mp4_path = tmp_path / "gate.mp4"
    mp4_path.write_bytes(b"fake_mp4")

    frames, meta = load_video_frames(
        mp4_path,
        VideoFrameSampleConfig(frame_stride=2, max_frames=2),
        decoder=_StubDecoder(),
    )
    assert meta.is_video_file is True
    assert meta.sampled_frames == 2
    assert len(frames) == 2


def test_opencv_video_decoder_behavior_with_mocked_cv2(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mp4_path = tmp_path / "cam.mp4"
    mp4_path.write_bytes(b"bytes")

    monkeypatch.setattr(importlib, "import_module", lambda _name: _make_fake_cv2())
    decoder = OpenCvVideoDecoder()
    frames, meta = decoder.decode_frames(
        mp4_path, VideoFrameSampleConfig(frame_stride=2, max_frames=1)
    )
    assert len(frames) == 1
    assert meta.fps == 30.0
    assert frames[0].image_bytes == b"pngdata"

    monkeypatch.setattr(importlib, "import_module", lambda _name: _make_fake_cv2(opened=False))
    with pytest.raises(DataIOError):
        decoder.decode_frames(mp4_path, VideoFrameSampleConfig())

    monkeypatch.setattr(importlib, "import_module", lambda _name: _make_fake_cv2(fail_encode=True))
    with pytest.raises(DataIOError):
        decoder.decode_frames(mp4_path, VideoFrameSampleConfig())

    def _raise_missing(name: str) -> Any:
        raise ModuleNotFoundError(name)

    monkeypatch.setattr(importlib, "import_module", _raise_missing)
    with pytest.raises(DataIOError):
        decoder.decode_frames(mp4_path, VideoFrameSampleConfig())


def test_load_video_frames_errors(tmp_path: Path) -> None:
    with pytest.raises(DataIOError):
        load_video_frames(tmp_path / "does_not_exist")

    with pytest.raises(DataIOError):
        OpenCvVideoDecoder().decode_frames(tmp_path / "missing.mp4", VideoFrameSampleConfig())

    empty_dir = tmp_path / "empty_frames"
    empty_dir.mkdir()
    with pytest.raises(InvalidInputError):
        load_video_frames(empty_dir)

    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("hi", encoding="utf-8")
    with pytest.raises(InvalidInputError):
        load_video_frames(txt_file)
