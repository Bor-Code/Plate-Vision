import random

from plate_vision.data import (
    IndonesiaCountryProfile,
    IrelandCountryProfile,
    SouthAfricaCountryProfile,
    VietnamCountryProfile,
    get_country_profile,
)
from plate_vision.data.profiles import DEFAULT_PROFILE_REGISTRY


def test_global_32_country_profiles_registry_validation_and_correction() -> None:
    codes = DEFAULT_PROFILE_REGISTRY.available_codes()
    assert len(codes) == 32
    for code in ("IE", "ZA", "ID", "VN"):
        assert code in codes

    ie = get_country_profile("IE")
    assert isinstance(ie, IrelandCountryProfile)
    assert ie.is_valid("231-D-4567") is False
    assert ie.is_valid("231-AB-4567") is True
    assert ie.correct_confusions("23I-8B-4S67") == "231BB4567"

    za = get_country_profile("ZA")
    assert isinstance(za, SouthAfricaCountryProfile)
    assert za.is_valid("GP-12-ABCD") is True
    assert za.correct_confusions("8P-I2-5B2N") == "BP12SBZN"

    indonesia = get_country_profile("ID")
    assert isinstance(indonesia, IndonesiaCountryProfile)
    assert indonesia.is_valid("B-1234-ABC") is True
    assert indonesia.correct_confusions("8-I234-A5C") == "B1234ASC"

    vn = get_country_profile("VN")
    assert isinstance(vn, VietnamCountryProfile)
    assert vn.is_valid("51-F-12345") is True
    assert vn.correct_confusions("S1-8-I2345") == "51B12345"

    rng = random.Random(2032)
    for profile in (ie, za, indonesia, vn):
        for _ in range(10):
            sample = profile.sample_plate(rng)
            assert profile.is_valid(sample) is True
