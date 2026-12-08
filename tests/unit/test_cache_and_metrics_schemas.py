import pytest
from pydantic import ValidationError

from plate_vision.serving import CacheClearResponse, CacheStatsResponse


def test_cache_response_schemas_validation() -> None:
    stats = CacheStatsResponse(
        enabled=True,
        size=3,
        max_entries=128,
        hits=6,
        misses=4,
        hit_rate=0.6,
    )
    assert stats.enabled is True
    assert stats.hit_rate == 0.6

    with pytest.raises(ValidationError):
        CacheStatsResponse(
            enabled=True,
            size=0,
            max_entries=10,
            hits=0,
            misses=0,
            hit_rate=1.5,
        )

    with pytest.raises(ValidationError):
        CacheClearResponse.model_validate({"cleared_entries": 2, "cache_enabled": True, "extra": 1})

    cleared = CacheClearResponse(cleared_entries=3, cache_enabled=True)
    assert cleared.cleared_entries == 3
    assert cleared.cache_enabled is True
