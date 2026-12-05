import pytest

from plate_vision.data.models import BoundingBox
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline import (
    RedactionConfig,
    RedactionMode,
    redact_image_bytes,
)
from plate_vision.utils.exceptions import InvalidInputError


def test_redact_image_bytes_fallback_modes() -> None:
    grid = [[200 for _ in range(40)] for _ in range(24)]
    raw_png = encode_grayscale_png(grid)
    boxes = [BoundingBox(x_min=8.0, y_min=6.0, x_max=28.0, y_max=18.0)]

    for mode in (RedactionMode.BLUR, RedactionMode.PIXELATE, RedactionMode.SOLID_FILL):
        redacted = redact_image_bytes(
            raw_png,
            boxes,
            config=RedactionConfig(mode=mode, block_size=4, fill_value=0),
            use_opencv=False,
        )
        assert redacted.startswith(b"\x89PNG\r\n\x1a\n")

    with pytest.raises(InvalidInputError):
        redact_image_bytes(b"", boxes)


def test_redact_image_bytes_opencv_path_when_available() -> None:
    grid = [[180 for _ in range(48)] for _ in range(28)]
    raw_png = encode_grayscale_png(grid)
    boxes = [BoundingBox(x_min=6.0, y_min=6.0, x_max=34.0, y_max=20.0)]

    for mode in (RedactionMode.BLUR, RedactionMode.PIXELATE, RedactionMode.SOLID_FILL):
        out = redact_image_bytes(
            raw_png,
            boxes,
            config=RedactionConfig(mode=mode, block_size=6, fill_value=10),
            use_opencv=True,
        )
        assert out.startswith(b"\x89PNG\r\n\x1a\n")
