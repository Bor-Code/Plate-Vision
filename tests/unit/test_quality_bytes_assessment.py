import pytest

from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.pipeline.quality import (
    QualityIssue,
    QualityThresholds,
    assess_image_bytes_quality,
)
from plate_vision.utils.exceptions import InvalidInputError


def test_assess_image_bytes_quality_reports_good_and_low_light() -> None:
    good_grid = [[(x * 17 + y * 9) % 200 + 25 for x in range(40)] for y in range(24)]
    good_png = encode_grayscale_png(good_grid)
    good_report = assess_image_bytes_quality(good_png)
    assert good_report.is_acceptable is True
    assert good_report.quality_score == 1.0
    assert good_report.issues == ()

    dark_grid = [[8 for _ in range(40)] for _ in range(24)]
    dark_png = encode_grayscale_png(dark_grid)
    dark_report = assess_image_bytes_quality(dark_png)
    assert dark_report.is_acceptable is False
    assert QualityIssue.LOW_LIGHT in dark_report.issues
    assert dark_report.mean_brightness == 8.0

    relaxed = QualityThresholds(
        min_mean_brightness=0.0,
        min_contrast_std=0.0,
        min_sharpness_gradient=0.0,
    )
    relaxed_report = assess_image_bytes_quality(dark_png, thresholds=relaxed)
    assert relaxed_report.is_acceptable is True

    with pytest.raises(InvalidInputError):
        assess_image_bytes_quality(b"")
