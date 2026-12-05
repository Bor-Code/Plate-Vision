from pathlib import Path

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app


def test_serving_watchlist_persists_across_restarts_and_supports_bulk_and_profiles(
    tmp_path: Path,
) -> None:
    wl_path = tmp_path / "watchlist.json"
    app_first = create_app(config=ServingConfig(watchlist_json_path=wl_path))
    client_first = AsgiTestClient(app_first)

    bulk_resp = client_first.post(
        "/v1/watchlist/bulk",
        json={
            "entries": [
                {
                    "plate_text": "34BLK001",
                    "country_code": "TR",
                    "category": "stolen",
                    "note": "Alert",
                },
                {
                    "plate_text": "06VIP002",
                    "country_code": "TR",
                    "category": "vip",
                    "note": "Escort",
                },
            ]
        },
    )
    assert bulk_resp.status_code == 200
    assert bulk_resp.json()["count"] == 2
    assert wl_path.is_file()

    app_second = create_app(config=ServingConfig(watchlist_json_path=wl_path))
    client_second = AsgiTestClient(app_second)
    entries_resp = client_second.get("/v1/watchlist/entries")
    assert entries_resp.status_code == 200
    assert entries_resp.json()["count"] == 2

    profiles_resp = client_second.get("/v1/profiles")
    assert profiles_resp.status_code == 200
    profiles_data = profiles_resp.json()
    assert profiles_data["count"] >= 28
    assert "TR" in profiles_data["country_codes"]
    assert "DE" in profiles_data["country_codes"]

    validate_ok = client_second.post(
        "/v1/profiles/validate",
        json={"plate_text": "34 a8c 123", "country_code": "TR"},
    )
    assert validate_ok.status_code == 200
    val_data = validate_ok.json()
    assert val_data["corrected_text"] == "34ABC123"
    assert val_data["is_valid_format"] is True
    assert val_data["was_corrected"] is True

    validate_bad = client_second.post(
        "/v1/profiles/validate",
        json={"plate_text": "34ABC123", "country_code": "ZZ"},
    )
    assert validate_bad.status_code == 422

    assert 'route="/v1/watchlist/bulk",status="200"' in client_first.get("/metrics").text
    metrics_text = client_second.get("/metrics").text
    assert 'route="/v1/profiles",status="200"' in metrics_text
    assert 'route="/v1/profiles/validate",status="200"' in metrics_text


def test_create_app_env_watchlist_path_loads_persisted_entries(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wl_path = tmp_path / "env_watchlist.json"
    wl_path.write_text(
        '[{"plate_text": "35ENV35", "country_code": "TR", "category": "blocklist", "note": "env"}]',
        encoding="utf-8",
    )
    monkeypatch.setenv("PLATE_VISION_WATCHLIST_PATH", str(wl_path))

    app = create_app()
    client = AsgiTestClient(app)
    resp = client.get("/v1/watchlist/entries")
    assert resp.status_code == 200
    assert resp.json()["count"] == 1
    assert resp.json()["entries"][0]["plate_text"] == "35ENV35"
