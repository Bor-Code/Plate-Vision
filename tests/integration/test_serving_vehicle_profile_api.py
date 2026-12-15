from plate_vision.config.schema import ServingConfig
from plate_vision.pipeline.watchlist import (
    WatchlistCategory,
    WatchlistEntry,
    WatchlistMatcher,
)
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.video.enforcement import (
    EnforcementZoneRule,
    SignalPhase,
    TrafficEnforcementEngine,
    ViolationObservation,
    ViolationType,
)
from plate_vision.video.journey import CameraNode, CameraSighting, MultiCameraJourneyTracker
from plate_vision.video.parking import ParkingLotManager, ParkingTariffConfig
from plate_vision.video.toll import TollAccount, TollGantryEngine, VehicleTollClass


def test_vehicle_360_profile_endpoint_aggregates_all_domains() -> None:
    watchlist = WatchlistMatcher(
        entries=(
            WatchlistEntry(
                plate_text="34PRO360",
                country_code="TR",
                category=WatchlistCategory.VIP,
                note="executive vehicle",
            ),
        )
    )
    parking = ParkingLotManager(tariff=ParkingTariffConfig(hourly_rate=50.0), watchlist=watchlist)
    parking.register_subscription(
        plate_text="34PRO360",
        country_code="TR",
        holder_name="Deniz Yilmaz",
        plan_name="yearly",
        valid_until_epoch_ms=2_000_000_000_000,
    )
    parking.record_entry("34PRO360", country_code="TR", timestamp_ms=1_700_000_000_000)

    toll = TollGantryEngine()
    toll.register_account(
        TollAccount(
            plate_text="34PRO360",
            country_code="TR",
            vehicle_class=VehicleTollClass.PASSENGER,
            balance=350.0,
        )
    )

    enforcement = TrafficEnforcementEngine(
        rules=(
            EnforcementZoneRule(
                zone_id="Z1",
                violation_type=ViolationType.RED_LIGHT,
                fine_amount=1500.0,
            ),
        )
    )
    enforcement.evaluate(
        ViolationObservation(
            zone_id="Z1",
            plate_text="34PRO360",
            country_code="TR",
            timestamp_ms=1_700_000_010_000,
            confidence=0.95,
            signal_phase=SignalPhase.RED,
            signal_elapsed_ms=2000,
        )
    )

    journey = MultiCameraJourneyTracker()
    journey.register_camera(CameraNode(camera_id="GATE_1", latitude=41.0, longitude=29.0))
    journey.record_sighting(
        CameraSighting(
            camera_id="GATE_1",
            plate_text="34PRO360",
            country_code="TR",
            timestamp_ms=1_700_000_000_000,
            confidence=0.96,
        )
    )

    app = create_app(
        config=ServingConfig(),
        watchlist=watchlist,
        parking_manager=parking,
        toll_engine=toll,
        enforcement_engine=enforcement,
        journey_tracker=journey,
    )
    client = AsgiTestClient(app)

    resp = client.get("/v1/vehicles/34%20PRO%20360/profile?country_code=TR")
    assert resp.status_code == 200
    body = resp.json()
    assert body["plate_text"] == "34PRO360"
    assert len(body["watchlist_matches"]) == 1
    assert body["active_parking"] is not None
    assert body["subscription"]["holder_name"] == "Deniz Yilmaz"
    assert body["toll_account"]["balance"] == 350.0
    assert len(body["enforcement_tickets"]) == 1
    assert body["journey_sightings_count"] == 1
    assert body["visited_camera_ids"] == ["GATE_1"]

    empty_resp = client.get("/v1/vehicles/06NOVISIT/profile?country_code=TR")
    assert empty_resp.status_code == 200
    assert empty_resp.json()["journey_sightings_count"] == 0
