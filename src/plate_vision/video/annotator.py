import importlib
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline.rectification import decode_image_to_grayscale
from plate_vision.pipeline.runner import PlatePredictionResult
from plate_vision.utils.exceptions import InvalidInputError
from plate_vision.video.processor import VideoFrameInput, VideoFrameResult


class AnnotatedFrameConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    box_color_bgr: tuple[int, int, int] = (94, 197, 34)
    line_thickness: int = Field(default=2, ge=1, le=12)
    font_scale: float = Field(default=0.6, gt=0.1, le=3.0)
    draw_label: bool = Field(default=True)
    grayscale_border_value: int = Field(default=255, ge=0, le=255)


def _clamp_box(
    bbox: BoundingBox,
    width: int,
    height: int,
) -> tuple[int, int, int, int]:
    x0 = max(0, min(width - 1, int(bbox.x_min)))
    y0 = max(0, min(height - 1, int(bbox.y_min)))
    x1 = max(0, min(width - 1, int(bbox.x_max)))
    y1 = max(0, min(height - 1, int(bbox.y_max)))
    return x0, y0, x1, y1


def _draw_grayscale_box(
    grid: list[list[int]],
    bbox: BoundingBox,
    thickness: int,
    border_value: int,
) -> None:
    height = len(grid)
    width = len(grid[0])
    x0, y0, x1, y1 = _clamp_box(bbox, width, height)
    if x1 <= x0 or y1 <= y0:
        return
    for offset in range(thickness):
        top = min(height - 1, y0 + offset)
        bottom = max(0, y1 - offset)
        for x in range(x0, x1 + 1):
            grid[top][x] = border_value
            grid[bottom][x] = border_value
        left = min(width - 1, x0 + offset)
        right = max(0, x1 - offset)
        for y in range(y0, y1 + 1):
            grid[y][left] = border_value
            grid[y][right] = border_value


def _annotate_opencv_bgr(
    image_bytes: bytes,
    predictions: Sequence[PlatePredictionResult],
    config: AnnotatedFrameConfig,
) -> bytes | None:
    try:
        cv2 = importlib.import_module("cv2")
        np = importlib.import_module("numpy")
    except Exception:
        return None
    buf = np.frombuffer(image_bytes, dtype=np.uint8)
    bgr = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    shape = getattr(bgr, "shape", None)
    if bgr is None or not isinstance(shape, tuple) or len(shape) < 2:
        return None
    height, width = int(shape[0]), int(shape[1])
    for pred in predictions:
        x0, y0, x1, y1 = _clamp_box(pred.bbox, width, height)
        if x1 <= x0 or y1 <= y0:
            continue
        cv2.rectangle(
            bgr,
            (x0, y0),
            (x1, y1),
            config.box_color_bgr,
            config.line_thickness,
        )
        if config.draw_label:
            label = f"{pred.plate_text} {round(pred.combined_confidence * 100)}%"
            text_size, baseline = cv2.getTextSize(
                label,
                cv2.FONT_HERSHEY_SIMPLEX,
                config.font_scale,
                1,
            )
            text_w, text_h = int(text_size[0]), int(text_size[1])
            top_y = max(text_h + baseline + 4, y0)
            cv2.rectangle(
                bgr,
                (x0, max(0, top_y - text_h - baseline - 4)),
                (min(width - 1, x0 + text_w + 6), top_y),
                (11, 17, 32),
                -1,
            )
            cv2.putText(
                bgr,
                label,
                (x0 + 3, max(text_h, top_y - baseline - 1)),
                cv2.FONT_HERSHEY_SIMPLEX,
                config.font_scale,
                config.box_color_bgr,
                1,
                cv2.LINE_AA,
            )
    ok, encoded = cv2.imencode(".png", bgr)
    if not ok:
        return None
    return bytes(encoded.tobytes())


def annotate_frame_bytes(
    image_bytes: bytes,
    predictions: Sequence[PlatePredictionResult],
    config: AnnotatedFrameConfig | None = None,
    *,
    use_opencv: bool = True,
) -> bytes:
    if not image_bytes:
        raise InvalidInputError("image_bytes must not be empty")
    active_config = config if config is not None else AnnotatedFrameConfig()
    if use_opencv:
        cv_png = _annotate_opencv_bgr(image_bytes, predictions, active_config)
        if cv_png is not None:
            return cv_png
    grid = [list(row) for row in decode_image_to_grayscale(image_bytes)]
    for pred in predictions:
        _draw_grayscale_box(
            grid,
            pred.bbox,
            active_config.line_thickness,
            active_config.grayscale_border_value,
        )
    return encode_grayscale_png(grid)


def export_annotated_frames(
    frame_inputs: Sequence[VideoFrameInput],
    frame_results: Sequence[VideoFrameResult],
    output_dir: Path,
    *,
    config: AnnotatedFrameConfig | None = None,
    use_opencv: bool = True,
) -> tuple[Path, ...]:
    if len(frame_inputs) != len(frame_results):
        raise InvalidInputError(
            "frame_inputs and frame_results must have the same length",
            details={
                "frame_inputs": len(frame_inputs),
                "frame_results": len(frame_results),
            },
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for frame_in, frame_res in zip(frame_inputs, frame_results, strict=True):
        predictions = tuple(det.prediction for det in frame_res.tracked_detections)
        annotated = annotate_frame_bytes(
            frame_in.image_bytes,
            predictions,
            config=config,
            use_opencv=use_opencv,
        )
        out_path = output_dir / f"frame_{frame_in.frame_index:05d}.png"
        out_path.write_bytes(annotated)
        written.append(out_path)
    return tuple(written)


__all__ = [
    "AnnotatedFrameConfig",
    "annotate_frame_bytes",
    "export_annotated_frames",
]
