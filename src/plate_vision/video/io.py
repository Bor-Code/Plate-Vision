import importlib
from pathlib import Path
from typing import Final, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import DataIOError, InvalidInputError
from plate_vision.video.processor import VideoFrameInput

IMAGE_FRAME_EXTENSIONS: Final[frozenset[str]] = frozenset({".png", ".jpg", ".jpeg", ".webp"})
VIDEO_FILE_EXTENSIONS: Final[frozenset[str]] = frozenset({".mp4", ".avi", ".mov", ".mkv", ".webm"})


class VideoFrameSampleConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    frame_stride: int = Field(default=1, ge=1)
    max_frames: int | None = Field(default=None, ge=1)
    fallback_fps: float = Field(default=25.0, gt=0.0)


class VideoSourceMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source_path: str = Field(min_length=1)
    is_video_file: bool
    fps: float = Field(gt=0.0)
    total_frames_read: int = Field(ge=0)
    sampled_frames: int = Field(ge=0)


@runtime_checkable
class VideoDecoderProtocol(Protocol):
    def decode_frames(
        self,
        video_path: Path,
        config: VideoFrameSampleConfig,
    ) -> tuple[list[VideoFrameInput], VideoSourceMetadata]: ...


class OpenCvVideoDecoder:
    def decode_frames(
        self,
        video_path: Path,
        config: VideoFrameSampleConfig,
    ) -> tuple[list[VideoFrameInput], VideoSourceMetadata]:
        if not video_path.exists() or not video_path.is_file():
            raise DataIOError(
                f"Video file does not exist: {video_path}",
                details={"path": str(video_path)},
            )
        try:
            cv2 = importlib.import_module("cv2")
        except ModuleNotFoundError as exc:
            raise DataIOError(
                "OpenCV (cv2) is required to decode video files; install opencv-python-headless",
                details={"path": str(video_path)},
            ) from exc

        cap = cv2.VideoCapture(str(video_path))
        try:
            if not cap.isOpened():
                raise DataIOError(
                    f"Failed to open video file: {video_path}",
                    details={"path": str(video_path)},
                )
            raw_fps = float(cap.get(cv2.CAP_PROP_FPS))
            fps = raw_fps if raw_fps > 0.0 else config.fallback_fps

            frames: list[VideoFrameInput] = []
            raw_index = 0
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                if raw_index % config.frame_stride == 0:
                    encoded_ok, buf = cv2.imencode(".png", frame)
                    if not encoded_ok:
                        raise DataIOError(
                            f"Failed to encode frame {raw_index} from video: {video_path}",
                            details={"path": str(video_path), "frame_index": raw_index},
                        )
                    frames.append(
                        VideoFrameInput(
                            frame_index=raw_index,
                            timestamp_ms=round((raw_index * 1000.0) / fps, 4),
                            image_bytes=bytes(buf.tobytes()),
                        )
                    )
                    if config.max_frames is not None and len(frames) >= config.max_frames:
                        raw_index += 1
                        break
                raw_index += 1
        finally:
            cap.release()

        if not frames:
            raise InvalidInputError(
                f"Video file yielded zero frames: {video_path}",
                details={"path": str(video_path)},
            )

        metadata = VideoSourceMetadata(
            source_path=str(video_path),
            is_video_file=True,
            fps=fps,
            total_frames_read=raw_index,
            sampled_frames=len(frames),
        )
        return frames, metadata


def load_video_frames(
    source_path: Path,
    config: VideoFrameSampleConfig | None = None,
    *,
    decoder: VideoDecoderProtocol | None = None,
) -> tuple[list[VideoFrameInput], VideoSourceMetadata]:
    active_config = config if config is not None else VideoFrameSampleConfig()
    if not source_path.exists():
        raise DataIOError(
            f"Video source path does not exist: {source_path}",
            details={"path": str(source_path)},
        )

    if source_path.is_dir():
        all_files = [
            path
            for path in sorted(source_path.iterdir())
            if path.is_file() and path.suffix.lower() in IMAGE_FRAME_EXTENSIONS
        ]
        if not all_files:
            raise InvalidInputError(
                f"Directory contains no image frames: {source_path}",
                details={"path": str(source_path)},
            )
        sampled_indices_and_paths = [
            (idx, path)
            for idx, path in enumerate(all_files)
            if idx % active_config.frame_stride == 0
        ]
        if active_config.max_frames is not None:
            sampled_indices_and_paths = sampled_indices_and_paths[: active_config.max_frames]

        frames = [
            VideoFrameInput(
                frame_index=idx,
                timestamp_ms=round((idx * 1000.0) / active_config.fallback_fps, 4),
                image_bytes=path.read_bytes(),
            )
            for idx, path in sampled_indices_and_paths
        ]
        metadata = VideoSourceMetadata(
            source_path=str(source_path),
            is_video_file=False,
            fps=active_config.fallback_fps,
            total_frames_read=len(all_files),
            sampled_frames=len(frames),
        )
        return frames, metadata

    if source_path.is_file() and source_path.suffix.lower() in VIDEO_FILE_EXTENSIONS:
        active_decoder: VideoDecoderProtocol = (
            decoder if decoder is not None else OpenCvVideoDecoder()
        )
        return active_decoder.decode_frames(source_path, active_config)

    raise InvalidInputError(
        f"Unsupported video source path or extension: {source_path}",
        details={"path": str(source_path)},
    )


__all__ = [
    "IMAGE_FRAME_EXTENSIONS",
    "VIDEO_FILE_EXTENSIONS",
    "OpenCvVideoDecoder",
    "VideoDecoderProtocol",
    "VideoFrameSampleConfig",
    "VideoSourceMetadata",
    "load_video_frames",
]
