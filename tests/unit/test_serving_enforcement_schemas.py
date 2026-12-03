import pytest
from pydantic import ValidationError

from plate_vision.serving import (
    EnforcementEvaluateRequest,
    EnforcementExemptRequest,
    EnforcementRuleRegisterRequest,
)
from plate_vision.video import SignalPhase, ViolationType


def test_serving_enforcement_schemas_valid_and_defaults() -> None:
    rule_req = EnforcementRuleRegisterRequest(
        zone_id="junction_01",
        violation_type=ViolationType.RED_LIGHT,
        fine_amount=1500.0,
    )
    assert rule_req.currency == "TRY"
    assert rule_req.red_light_grace_ms == 500
    assert rule_req.cooldown_seconds == 60.0
    assert rule_req.min_confidence == 0.75

    exempt_req = EnforcementExemptRequest(plate_text="34BUS001", zone_id="bus_01")
    assert exempt_req.country_code == "TR"
    assert exempt_req.zone_id == "bus_01"

    eval_req = EnforcementEvaluateRequest(
        zone_id="junction_01",
        plate_text="34ABC123",
        timestamp_ms=10_000,
        confidence=0.92,
        signal_phase=SignalPhase.RED,
        signal_elapsed_ms=1200,
    )
    assert eval_req.country_code == "TR"
    assert eval_req.frame_indices == (0,)


def test_serving_enforcement_schemas_reject_invalid_fields() -> None:
    with pytest.raises(ValidationError):
        EnforcementRuleRegisterRequest(
            zone_id="junction_01",
            violation_type=ViolationType.RED_LIGHT,
            fine_amount=-10.0,
        )

    with pytest.raises(ValidationError):
        EnforcementEvaluateRequest(
            zone_id="junction_01",
            plate_text="34ABC123",
            timestamp_ms=10_000,
            confidence=1.5,
        )

    with pytest.raises(ValidationError):
        EnforcementExemptRequest.model_validate(
            {
                "plate_text": "34ABC123",
                "unexpected": True,
            }
        )
