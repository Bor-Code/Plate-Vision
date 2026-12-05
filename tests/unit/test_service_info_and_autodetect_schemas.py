import pytest
from pydantic import ValidationError

from plate_vision.serving.schemas import (
    CountryAutoDetectRequest,
    ServiceInfoResponse,
)


def test_country_autodetect_and_service_info_schema_validation() -> None:
    req = CountryAutoDetectRequest(plate_text="34ABC123", candidate_countries=("TR", "DE"))
    assert req.plate_text == "34ABC123"
    assert req.candidate_countries == ("TR", "DE")

    with pytest.raises(ValidationError):
        CountryAutoDetectRequest(plate_text="")

    info = ServiceInfoResponse(
        service="plate-vision",
        version="0.1.0",
        inference_backend="fast_alpr",
        detector_model="yolo-v9-s-608-license-plate-end2end",
        ocr_model="cct-s-v2-global-model",
        audit_storage_backend="sqlite",
        watchlist_persistent=True,
        webhook_configured=False,
        registered_countries_count=28,
    )
    assert info.audit_storage_backend == "sqlite"
    assert info.registered_countries_count == 28
