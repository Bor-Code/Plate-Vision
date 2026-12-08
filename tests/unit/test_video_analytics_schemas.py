import pytest
from pydantic import ValidationError

from plate_vision.serving import (
    SinglePredictRequest,
    VideoAnalyticsPredictRequest,
    VideoAnalyticsPredictResponse,
)
from plate_vision.video import TrackAnalyticsSummary, TrafficAnalyticsReport, VideoStreamSummary


def test_video_analytics_predict_schemas_validation() -> None:
    req = VideoAnalyticsPredictRequest(
        frames=(SinglePredictRequest(image_base64="AAAA", mime_type="image/png"),),
    )
    assert req.fps == 30.0
    assert req.pixels_per_meter == 25.0
    assert req.speed_limit_kmh == 90.0

    with pytest.raises(ValidationError):
        VideoAnalyticsPredictRequest(
            frames=(SinglePredictRequest(image_base64="AAAA"),),
            pixels_per_meter=0.0,
        )

    with pytest.raises(ValidationError):
        VideoAnalyticsPredictRequest.model_validate(
            {
                "frames": [{"image_base64": "AAAA"}],
                "unexpected_field": True,
            }
        )

    resp = VideoAnalyticsPredictResponse(
        stream_summary=VideoStreamSummary(
            frames_processed=1,
            unique_tracks=1,
            final_tracks=(),
            frame_results=(),
        ),
        analytics=TrafficAnalyticsReport(
            total_vehicles=1,
            mean_dwell_time_seconds=0.5,
            mean_speed_kmh=42.0,
            speeding_count=0,
            country_distribution={"TR": 1},
            track_summaries=(
                TrackAnalyticsSummary(
                    track_id=1,
                    plate_text="34SVS06",
                    country_code="TR",
                    observations=2,
                    dwell_time_seconds=0.5,
                    displacement_pixels=50.0,
                    estimated_speed_kmh=42.0,
                    is_speeding=False,
                ),
            ),
        ),
    )
    assert resp.analytics.total_vehicles == 1
    assert resp.analytics.track_summaries[0].plate_text == "34SVS06"
