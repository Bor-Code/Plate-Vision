import random

from plate_vision.config.schema import ServingConfig
from plate_vision.data.profiles import get_country_profile
from plate_vision.data.synthetic import SyntheticPlateConfig, generate_synthetic_sample
from plate_vision.pipeline.postprocess import MultiCountryPostProcessor
from plate_vision.serving.app import AsgiTestClient, create_app


def test_global_32_country_profiles_resolution_synthesis_and_serving() -> None:
    processor = MultiCountryPostProcessor()
    assert len(processor.country_codes) == 32
    assert set(processor.country_codes) == {
        "TR",
        "DE",
        "GB",
        "AZ",
        "FR",
        "IT",
        "ES",
        "NL",
        "US",
        "CA",
        "JP",
        "KR",
        "BR",
        "MX",
        "AE",
        "SA",
        "IN",
        "AU",
        "PL",
        "SE",
        "CH",
        "AT",
        "BE",
        "PT",
        "CN",
        "RU",
        "CZ",
        "SG",
        "IE",
        "ZA",
        "ID",
        "VN",
    }

    ie_res = processor.resolve("231-AB-4567")
    assert ie_res.country_code == "IE"
    assert ie_res.corrected_text == "231AB4567"
    assert ie_res.is_valid_format is True

    za_res = processor.resolve("GP-12-ABCD")
    assert za_res.country_code == "ZA"
    assert za_res.corrected_text == "GP12ABCD"
    assert za_res.is_valid_format is True

    id_res = processor.resolve("B-1234-ABC")
    assert id_res.country_code == "ID"
    assert id_res.corrected_text == "B1234ABC"
    assert id_res.is_valid_format is True

    vn_res = processor.resolve("51-F-12345")
    assert vn_res.country_code == "VN"
    assert vn_res.corrected_text == "51F12345"
    assert vn_res.is_valid_format is True

    regional = MultiCountryPostProcessor(country_codes=("IE", "ZA", "ID", "VN"))
    assert regional.resolve("23I8B4S67").corrected_text == "231BB4567"
    assert regional.resolve("8PI25B2N").corrected_text == "BP12SBZN"
    assert regional.resolve("8I234A5C").corrected_text == "B1234ASC"
    assert regional.resolve("S18I2345").corrected_text == "51B12345"

    rng = random.Random(2032)
    cfg = SyntheticPlateConfig()
    for code in ("IE", "ZA", "ID", "VN"):
        profile = get_country_profile(code)
        plate = profile.sample_plate(rng)
        assert profile.is_valid(plate) is True
        grid, png_bytes, bbox = generate_synthetic_sample(plate, cfg, rng)
        assert len(grid) == 32
        assert len(png_bytes) > 64
        assert bbox.width > 0

    client = AsgiTestClient(create_app(config=ServingConfig()))
    profiles_resp = client.get("/v1/profiles")
    assert profiles_resp.status_code == 200
    assert profiles_resp.json()["count"] == 32

    detect_vn = client.post("/v1/profiles/detect", json={"plate_text": "51-F-12345"})
    assert detect_vn.status_code == 200
    assert detect_vn.json()["country_code"] == "VN"
    assert detect_vn.json()["is_valid_format"] is True
