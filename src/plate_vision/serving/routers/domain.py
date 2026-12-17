import time
from urllib.parse import unquote

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse
from starlette.concurrency import run_in_threadpool

from plate_vision.data.profiles import get_country_profile
from plate_vision.db import (
    ParkingSite,
    SiteRegistryManager,
    SiteSummaryReport,
    TenantWatchlistEntry,
)
from plate_vision.pipeline.rectification import decode_image_to_grayscale
from plate_vision.serving.gate_bridge import GateBridgeConfig, GateRelayDispatchRecord
from plate_vision.serving.schemas import (
    CameraFrameScanRequest,
    CameraFrameScanResponse,
    CameraHistoryResponse,
    CameraListResponse,
    CameraRegisterRequest,
    CameraRemoveResponse,
    CameraTamperAlertsResponse,
    CameraTamperCheckRequest,
    CameraTriggerPlateRequest,
    CameraWallResponse,
    CameraWallTile,
    CorridorCheckpointEventRequest,
    EnforcementEvaluateRequest,
    EnforcementEvaluateResponse,
    EnforcementExemptRequest,
    EnforcementExemptResponse,
    EnforcementRuleRegisterRequest,
    EnforcementTicketsResponse,
    FleetCheckInRequest,
    FleetCheckOutRequest,
    GateHardwareConfigRequest,
    GateHardwarePulseRequest,
    GateHardwareStatusResponse,
    JourneyQueryRequest,
    LezInspectRequest,
    OperatorShiftPerformanceItem,
    ParkingGateEventRequest,
    ParkingStatusResponse,
    ParkingSubscriptionCreateRequest,
    ParkingSubscriptionRemoveResponse,
    ParkingSubscriptionsResponse,
    ParkingTariffUpdateRequest,
    ParkingTicketDetailResponse,
    ParkingTicketsListResponse,
    ParkingZonesResponse,
    ParkingZoneUpsertRequest,
    ReservationCancelResponse,
    ReservationCreateRequest,
    ReservationsListResponse,
    ShiftCloseRequest,
    ShiftOpenRequest,
    ShiftPerformanceResponse,
    ShiftsListResponse,
    SiteCreateRequest,
    SiteDeleteResponse,
    SitesListResponse,
    SiteWatchlistRemoveResponse,
    SiteWatchlistResponse,
    SiteWatchlistUpsertRequest,
    TicketCheckoutRequest,
    TicketCheckoutResponse,
    TollAccountRegisterRequest,
    TollPassageRequest,
    TollTopUpRequest,
    ValetCheckInRequest,
    ValetTicketsListResponse,
    VehicleProfileResponse,
    VisitorPassCreateRequest,
    VisitorPassesResponse,
    VisitorPassRemoveResponse,
)
from plate_vision.serving.shifts import OperatorShiftRecord, ShiftZReport
from plate_vision.serving.state import (
    ServingState,
    decode_base64_payload,
    predict_bytes_with_optional_country,
)
from plate_vision.serving.tickets import render_ticket_qr_svg
from plate_vision.utils.exceptions import InvalidInputError
from plate_vision.utils.storage import search_audit_records
from plate_vision.video.cameras import CameraDispatchResult, CameraStreamConfig
from plate_vision.video.corridor import (
    CorridorAnalyticsSummary,
    CorridorEntryObservation,
    CorridorPassageRecord,
)
from plate_vision.video.enforcement import (
    EnforcementSummary,
    EnforcementZoneRule,
    ViolationObservation,
)
from plate_vision.video.fleet import (
    FleetCheckInObservation,
    FleetOperationsSummary,
    FleetTurnaroundRecord,
)
from plate_vision.video.journey import CameraSighting, VehicleJourneyReport
from plate_vision.video.lez import LezEnforcementSummary, LezInspectionResult
from plate_vision.video.parking import (
    GateAccessDecision,
    ParkingAnalyticsReport,
    ParkingSubscription,
    ParkingTariffConfig,
    ParkingZone,
    VisitorPass,
)
from plate_vision.video.reservations import ParkingReservation
from plate_vision.video.tamper import FrameHealthAssessment
from plate_vision.video.toll import TollAccount, TollCollectionSummary, TollTransaction
from plate_vision.video.valet import ValetStatus, ValetTicket


def _resolve_sites(state: ServingState) -> SiteRegistryManager:
    if state.sites is not None:
        return state.sites
    return SiteRegistryManager(state.db_engine)


def build_domain_router(state: ServingState) -> APIRouter:
    router = APIRouter()

    @router.post("/v1/parking/entry", response_model=GateAccessDecision)
    async def parking_entry(
        payload: ParkingGateEventRequest,
        request: Request,
    ) -> GateAccessDecision:
        start = time.perf_counter()
        site_mgr = _resolve_sites(state)
        site_id = site_mgr.resolve_site_id(request.headers.get("x-site-id"))
        decision = state.parking.record_entry(
            payload.plate_text,
            country_code=payload.country_code,
            timestamp_ms=payload.timestamp_ms,
            zone_id=payload.zone_id,
        )
        if decision.open_barrier and decision.session is not None:
            site_mgr.record_activity(
                site_id=site_id,
                event_type="entry",
                plate_text=decision.session.plate_text,
                amount=0.0,
                created_epoch_ms=decision.session.entry_timestamp_ms,
            )
            state.tickets.issue_ticket(
                plate_text=decision.session.plate_text,
                country_code=decision.session.country_code,
                zone_id=decision.session.zone_id,
                issued_epoch_ms=decision.session.entry_timestamp_ms,
            )
            matched_res = state.reservations.find_active_reservation(
                decision.session.plate_text,
                country_code=decision.session.country_code,
                at_epoch_ms=decision.session.entry_timestamp_ms,
            )
            if matched_res is not None:
                state.reservations.mark_checked_in(matched_res.reservation_id)
        state.gate_bridge.dispatch_decision(
            decision,
            direction="entry",
            plate_text=payload.plate_text,
        )
        state.event_hub.publish(
            event_type="parking_entry",
            plate_text=decision.session.plate_text if decision.session else payload.plate_text,
            country_code=payload.country_code,
            summary=f"[{site_id}] Parking entry ({decision.reason}): {payload.plate_text}",
            severity="ok" if decision.open_barrier else "warn",
        )
        state.plugins.dispatch(
            "parking_entry",
            {
                "site_id": site_id,
                "plate_text": decision.session.plate_text
                if decision.session
                else payload.plate_text,
                "country_code": payload.country_code,
                "open_barrier": decision.open_barrier,
                "reason": decision.reason,
                "zone_id": payload.zone_id,
                "timestamp_ms": payload.timestamp_ms,
            },
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/parking/entry", 200, elapsed_ms)
        return decision

    @router.post("/v1/parking/exit", response_model=GateAccessDecision)
    async def parking_exit(
        payload: ParkingGateEventRequest,
        request: Request,
    ) -> GateAccessDecision:
        start = time.perf_counter()
        site_mgr = _resolve_sites(state)
        site_id = site_mgr.resolve_site_id(request.headers.get("x-site-id"))
        decision = state.parking.record_exit(
            payload.plate_text,
            country_code=payload.country_code,
            timestamp_ms=payload.timestamp_ms,
        )
        if decision.open_barrier and decision.session is not None:
            site_mgr.record_activity(
                site_id=site_id,
                event_type="exit",
                plate_text=decision.session.plate_text,
                amount=float(decision.session.fee_amount),
                created_epoch_ms=decision.session.exit_timestamp_ms,
            )
        state.gate_bridge.dispatch_decision(
            decision,
            direction="exit",
            plate_text=payload.plate_text,
        )
        state.event_hub.publish(
            event_type="parking_exit",
            plate_text=decision.session.plate_text if decision.session else payload.plate_text,
            country_code=payload.country_code,
            summary=f"[{site_id}] Parking exit ({decision.reason}): {payload.plate_text}",
            severity="ok" if decision.open_barrier else "warn",
        )
        state.plugins.dispatch(
            "parking_exit",
            {
                "site_id": site_id,
                "plate_text": decision.session.plate_text
                if decision.session
                else payload.plate_text,
                "country_code": payload.country_code,
                "open_barrier": decision.open_barrier,
                "reason": decision.reason,
                "timestamp_ms": payload.timestamp_ms,
            },
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/parking/exit", 200, elapsed_ms)
        return decision

    @router.get("/v1/parking/status", response_model=ParkingStatusResponse)
    async def parking_status() -> ParkingStatusResponse:
        status = ParkingStatusResponse(
            occupancy_count=state.parking.occupancy_count,
            capacity=state.parking.capacity,
            total_revenue=state.parking.total_revenue(),
            active_sessions=state.parking.active_sessions(),
            closed_sessions=state.parking.closed_sessions(),
        )
        state.metrics.record_request("/v1/parking/status", 200, 0.1)
        return status

    @router.get("/v1/parking/tickets", response_model=ParkingTicketsListResponse)
    async def list_parking_tickets(limit: int = 30) -> ParkingTicketsListResponse:
        tickets = state.tickets.list_tickets(limit=limit)
        state.metrics.record_request("/v1/parking/tickets", 200, 0.1)
        return ParkingTicketsListResponse(tickets=tickets, count=len(tickets))

    @router.get("/v1/parking/tickets/{ticket_code}", response_model=ParkingTicketDetailResponse)
    async def get_parking_ticket(ticket_code: str) -> ParkingTicketDetailResponse:
        ticket = state.tickets.get_ticket(ticket_code)
        state.metrics.record_request("/v1/parking/tickets/{ticket_code}", 200, 0.1)
        return ParkingTicketDetailResponse(
            ticket=ticket,
            qr_svg=render_ticket_qr_svg(ticket.ticket_code),
        )

    @router.post(
        "/v1/parking/tickets/{ticket_code}/checkout", response_model=TicketCheckoutResponse
    )
    async def checkout_parking_ticket(
        ticket_code: str,
        payload: TicketCheckoutRequest,
    ) -> TicketCheckoutResponse:
        ticket = state.tickets.get_ticket(ticket_code)
        exit_ts = (
            payload.timestamp_ms if payload.timestamp_ms is not None else int(time.time() * 1000)
        )
        decision = state.parking.record_exit(
            ticket.plate_text,
            country_code=ticket.country_code,
            timestamp_ms=exit_ts,
        )
        fee = decision.session.fee_amount if decision.session is not None else 0.0
        closed = state.tickets.close_ticket(
            ticket.ticket_code,
            closed_epoch_ms=exit_ts,
            fee_amount=fee,
        )
        state.gate_bridge.dispatch_decision(
            decision,
            direction="exit",
            plate_text=ticket.plate_text,
        )
        state.metrics.record_request("/v1/parking/tickets/{ticket_code}/checkout", 200, 0.1)
        return TicketCheckoutResponse(
            ticket=closed,
            decision=decision,
            qr_svg=render_ticket_qr_svg(closed.ticket_code),
        )

    @router.get("/v1/parking/reservations", response_model=ReservationsListResponse)
    async def list_parking_reservations(
        include_inactive: bool = False,
    ) -> ReservationsListResponse:
        items = state.reservations.list_reservations(include_inactive=include_inactive)
        state.metrics.record_request("/v1/parking/reservations", 200, 0.1)
        return ReservationsListResponse(reservations=items, count=len(items))

    @router.post("/v1/parking/reservations", response_model=ParkingReservation)
    async def create_parking_reservation(
        payload: ReservationCreateRequest,
    ) -> ParkingReservation:
        rec = state.reservations.create_reservation(
            plate_text=payload.plate_text,
            country_code=payload.country_code,
            slot_code=payload.slot_code,
            zone_id=payload.zone_id,
            holder_name=payload.holder_name,
            start_epoch_ms=payload.start_epoch_ms,
            end_epoch_ms=payload.end_epoch_ms,
            duration_hours=payload.duration_hours,
        )
        state.metrics.record_request("/v1/parking/reservations", 200, 0.1)
        return rec

    @router.delete(
        "/v1/parking/reservations/{reservation_id}",
        response_model=ReservationCancelResponse,
    )
    async def cancel_parking_reservation(
        reservation_id: str,
    ) -> ReservationCancelResponse:
        cancelled = state.reservations.cancel_reservation(reservation_id)
        state.metrics.record_request("/v1/parking/reservations/{reservation_id}", 200, 0.1)
        return ReservationCancelResponse(reservation_id=reservation_id, cancelled=cancelled)

    @router.get("/v1/parking/tariff", response_model=ParkingTariffConfig)
    async def parking_get_tariff() -> ParkingTariffConfig:
        state.metrics.record_request("/v1/parking/tariff", 200, 0.1)
        return state.parking.tariff

    @router.post("/v1/parking/tariff", response_model=ParkingTariffConfig)
    async def parking_update_tariff(
        payload: ParkingTariffUpdateRequest,
    ) -> ParkingTariffConfig:
        updated = state.parking.update_tariff(
            ParkingTariffConfig(
                grace_period_minutes=payload.grace_period_minutes,
                hourly_rate=payload.hourly_rate,
                daily_max_rate=payload.daily_max_rate,
                vip_free_parking=payload.vip_free_parking,
                currency=payload.currency,
            )
        )
        state.metrics.record_request("/v1/parking/tariff", 200, 0.1)
        return updated

    @router.get("/v1/parking/analytics", response_model=ParkingAnalyticsReport)
    async def parking_analytics(
        since_epoch_ms: int | None = None,
        until_epoch_ms: int | None = None,
    ) -> ParkingAnalyticsReport:
        report = state.parking.analytics_report(
            since_epoch_ms=since_epoch_ms,
            until_epoch_ms=until_epoch_ms,
        )
        state.metrics.record_request("/v1/parking/analytics", 200, 0.1)
        return report

    @router.get("/v1/parking/report.csv")
    async def parking_report_csv(
        since_epoch_ms: int | None = None,
        until_epoch_ms: int | None = None,
    ) -> PlainTextResponse:
        csv_body = state.parking.export_sessions_csv(
            since_epoch_ms=since_epoch_ms,
            until_epoch_ms=until_epoch_ms,
        )
        state.metrics.record_request("/v1/parking/report.csv", 200, 0.1)
        return PlainTextResponse(
            content=csv_body,
            status_code=200,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="parking_report.csv"'},
        )

    @router.get("/v1/parking/subscriptions", response_model=ParkingSubscriptionsResponse)
    async def parking_list_subscriptions() -> ParkingSubscriptionsResponse:
        subs = state.parking.list_subscriptions()
        state.metrics.record_request("/v1/parking/subscriptions", 200, 0.1)
        return ParkingSubscriptionsResponse(subscriptions=subs, count=len(subs))

    @router.post("/v1/parking/subscriptions", response_model=ParkingSubscription)
    async def parking_create_subscription(
        payload: ParkingSubscriptionCreateRequest,
    ) -> ParkingSubscription:
        created = state.parking.register_subscription(
            plate_text=payload.plate_text,
            country_code=payload.country_code,
            holder_name=payload.holder_name,
            plan_name=payload.plan_name,
            valid_until_epoch_ms=payload.valid_until_epoch_ms,
            free_parking=payload.free_parking,
        )
        state.metrics.record_request("/v1/parking/subscriptions", 200, 0.1)
        return created

    @router.delete(
        "/v1/parking/subscriptions",
        response_model=ParkingSubscriptionRemoveResponse,
    )
    async def parking_remove_subscription(
        plate_text: str,
        country_code: str = "TR",
    ) -> ParkingSubscriptionRemoveResponse:
        removed = state.parking.remove_subscription(plate_text, country_code=country_code)
        state.metrics.record_request("/v1/parking/subscriptions", 200, 0.1)
        return ParkingSubscriptionRemoveResponse(
            plate_text=plate_text.strip().upper(),
            country_code=country_code.strip().upper(),
            removed=removed,
        )

    @router.get("/v1/parking/zones", response_model=ParkingZonesResponse)
    async def parking_list_zones() -> ParkingZonesResponse:
        zones = state.parking.list_zones()
        state.metrics.record_request("/v1/parking/zones", 200, 0.1)
        return ParkingZonesResponse(zones=zones, count=len(zones))

    @router.post("/v1/parking/zones", response_model=ParkingZone)
    async def parking_upsert_zone(payload: ParkingZoneUpsertRequest) -> ParkingZone:
        zone = state.parking.upsert_zone(
            payload.zone_id,
            name=payload.name,
            capacity=payload.capacity,
        )
        state.metrics.record_request("/v1/parking/zones", 200, 0.1)
        return zone

    @router.get("/v1/parking/visitors", response_model=VisitorPassesResponse)
    async def parking_list_visitors() -> VisitorPassesResponse:
        visitors = state.parking.list_visitor_passes()
        state.metrics.record_request("/v1/parking/visitors", 200, 0.1)
        return VisitorPassesResponse(visitors=visitors, count=len(visitors))

    @router.post("/v1/parking/visitors", response_model=VisitorPass)
    async def parking_create_visitor(payload: VisitorPassCreateRequest) -> VisitorPass:
        vpass = state.parking.register_visitor_pass(
            plate_text=payload.plate_text,
            country_code=payload.country_code,
            guest_name=payload.guest_name,
            zone_id=payload.zone_id,
            valid_until_epoch_ms=payload.valid_until_epoch_ms,
            free_minutes=payload.free_minutes,
        )
        state.metrics.record_request("/v1/parking/visitors", 200, 0.1)
        return vpass

    @router.delete("/v1/parking/visitors", response_model=VisitorPassRemoveResponse)
    async def parking_remove_visitor(
        plate_text: str,
        country_code: str = "TR",
    ) -> VisitorPassRemoveResponse:
        removed = state.parking.remove_visitor_pass(plate_text, country_code=country_code)
        state.metrics.record_request("/v1/parking/visitors", 200, 0.1)
        return VisitorPassRemoveResponse(
            plate_text=plate_text.strip().upper(),
            country_code=country_code.strip().upper(),
            removed=removed,
        )

    @router.post("/v1/corridor/entry", response_model=CorridorEntryObservation)
    async def corridor_entry(
        payload: CorridorCheckpointEventRequest,
    ) -> CorridorEntryObservation:
        start = time.perf_counter()
        observation = state.corridor.record_entry(
            payload.plate_text,
            country_code=payload.country_code,
            checkpoint_id=payload.checkpoint_id,
            timestamp_ms=payload.timestamp_ms,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/corridor/entry", 200, elapsed_ms)
        return observation

    @router.post("/v1/corridor/exit", response_model=CorridorPassageRecord)
    async def corridor_exit(
        payload: CorridorCheckpointEventRequest,
    ) -> CorridorPassageRecord:
        start = time.perf_counter()
        record = state.corridor.record_exit(
            payload.plate_text,
            country_code=payload.country_code,
            checkpoint_id=payload.checkpoint_id,
            timestamp_ms=payload.timestamp_ms,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/corridor/exit", 200, elapsed_ms)
        return record

    @router.get("/v1/corridor/summary", response_model=CorridorAnalyticsSummary)
    async def corridor_summary() -> CorridorAnalyticsSummary:
        summary = state.corridor.summarize()
        state.metrics.record_request("/v1/corridor/summary", 200, 0.1)
        return summary

    @router.post("/v1/lez/inspect", response_model=LezInspectionResult)
    async def lez_inspect(
        payload: LezInspectRequest,
    ) -> LezInspectionResult:
        start = time.perf_counter()
        result = state.lez.inspect(
            payload.plate_text,
            country_code=payload.country_code,
            day_of_month=payload.day_of_month,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/lez/inspect", 200, elapsed_ms)
        return result

    @router.get("/v1/lez/summary", response_model=LezEnforcementSummary)
    async def lez_summary() -> LezEnforcementSummary:
        summary = state.lez.summarize()
        state.metrics.record_request("/v1/lez/summary", 200, 0.1)
        return summary

    @router.post("/v1/journey/sighting", response_model=CameraSighting)
    async def journey_sighting(
        payload: CameraSighting,
    ) -> CameraSighting:
        start = time.perf_counter()
        recorded = state.journey.record_sighting(payload)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/journey/sighting", 200, elapsed_ms)
        return recorded

    @router.post("/v1/journey/query", response_model=VehicleJourneyReport)
    async def journey_query(
        payload: JourneyQueryRequest,
    ) -> VehicleJourneyReport:
        start = time.perf_counter()
        report = state.journey.build_journey(
            payload.plate_text,
            country_code=payload.country_code,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/journey/query", 200, elapsed_ms)
        return report

    @router.post("/v1/camera/tamper/check", response_model=FrameHealthAssessment)
    async def camera_tamper_check(
        payload: CameraTamperCheckRequest,
    ) -> FrameHealthAssessment:
        start = time.perf_counter()
        raw_bytes = decode_base64_payload(
            payload.image_base64,
            payload.mime_type,
            state.config,
        )

        def _evaluate_tamper() -> FrameHealthAssessment:
            grid = decode_image_to_grayscale(
                raw_bytes,
                max_payload_bytes=state.config.max_payload_bytes,
            )
            if payload.calibrate_reference:
                state.tamper.calibrate_reference(payload.camera_id, grid)
            return state.tamper.evaluate_grid(payload.camera_id, grid)

        assessment = await run_in_threadpool(_evaluate_tamper)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/camera/tamper/check", 200, elapsed_ms)
        return assessment

    @router.get("/v1/camera/tamper/alerts", response_model=CameraTamperAlertsResponse)
    async def camera_tamper_alerts() -> CameraTamperAlertsResponse:
        alerts = state.tamper.alerted_cameras()
        state.metrics.record_request("/v1/camera/tamper/alerts", 200, 0.1)
        return CameraTamperAlertsResponse(alerted_cameras=alerts, count=len(alerts))

    @router.post("/v1/fleet/check-in", response_model=FleetCheckInObservation)
    async def fleet_check_in(
        payload: FleetCheckInRequest,
    ) -> FleetCheckInObservation:
        start = time.perf_counter()
        observation = state.fleet.check_in(
            payload.plate_text,
            country_code=payload.country_code,
            carrier_name=payload.carrier_name,
            assigned_zone=payload.assigned_zone,
            timestamp_ms=payload.timestamp_ms,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/fleet/check-in", 200, elapsed_ms)
        return observation

    @router.post("/v1/fleet/check-out", response_model=FleetTurnaroundRecord)
    async def fleet_check_out(
        payload: FleetCheckOutRequest,
    ) -> FleetTurnaroundRecord:
        start = time.perf_counter()
        record = state.fleet.check_out(
            payload.plate_text,
            country_code=payload.country_code,
            timestamp_ms=payload.timestamp_ms,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/fleet/check-out", 200, elapsed_ms)
        return record

    @router.get("/v1/fleet/summary", response_model=FleetOperationsSummary)
    async def fleet_summary() -> FleetOperationsSummary:
        summary = state.fleet.summarize()
        state.metrics.record_request("/v1/fleet/summary", 200, 0.1)
        return summary

    @router.post("/v1/toll/account", response_model=TollAccount)
    async def toll_register_account(
        payload: TollAccountRegisterRequest,
    ) -> TollAccount:
        start = time.perf_counter()
        account = state.toll.register_account(
            TollAccount(
                plate_text=payload.plate_text,
                country_code=payload.country_code,
                vehicle_class=payload.vehicle_class,
                balance=payload.balance,
                postpaid_enabled=payload.postpaid_enabled,
                is_exempt=payload.is_exempt,
            )
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/toll/account", 200, elapsed_ms)
        return account

    @router.post("/v1/toll/top-up", response_model=TollAccount)
    async def toll_top_up(
        payload: TollTopUpRequest,
    ) -> TollAccount:
        start = time.perf_counter()
        updated = state.toll.top_up_account(
            payload.plate_text,
            payload.amount,
            country_code=payload.country_code,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/toll/top-up", 200, elapsed_ms)
        return updated

    @router.post("/v1/toll/passage", response_model=TollTransaction)
    async def toll_process_passage(
        payload: TollPassageRequest,
    ) -> TollTransaction:
        start = time.perf_counter()
        transaction = state.toll.process_passage(
            payload.plate_text,
            timestamp_ms=payload.timestamp_ms,
            country_code=payload.country_code,
            vehicle_class=payload.vehicle_class,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/toll/passage", 200, elapsed_ms)
        return transaction

    @router.get("/v1/toll/summary", response_model=TollCollectionSummary)
    async def toll_summary() -> TollCollectionSummary:
        summary = state.toll.summary()
        state.metrics.record_request("/v1/toll/summary", 200, 0.1)
        return summary

    @router.post("/v1/enforcement/rule", response_model=EnforcementZoneRule)
    async def enforcement_register_rule(
        payload: EnforcementRuleRegisterRequest,
    ) -> EnforcementZoneRule:
        start = time.perf_counter()
        rule = EnforcementZoneRule(
            zone_id=payload.zone_id,
            violation_type=payload.violation_type,
            fine_amount=payload.fine_amount,
            currency=payload.currency,
            red_light_grace_ms=payload.red_light_grace_ms,
            cooldown_seconds=payload.cooldown_seconds,
            min_confidence=payload.min_confidence,
        )
        state.enforcement.register_rule(rule)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/enforcement/rule", 200, elapsed_ms)
        return rule

    @router.post("/v1/enforcement/exempt", response_model=EnforcementExemptResponse)
    async def enforcement_add_exempt(
        payload: EnforcementExemptRequest,
    ) -> EnforcementExemptResponse:
        start = time.perf_counter()
        normalized = state.enforcement.add_exempt_plate(
            payload.plate_text,
            country_code=payload.country_code,
            zone_id=payload.zone_id,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/enforcement/exempt", 200, elapsed_ms)
        return EnforcementExemptResponse(
            plate_text=normalized,
            country_code=payload.country_code.strip().upper(),
            zone_id=payload.zone_id,
        )

    @router.post("/v1/enforcement/evaluate", response_model=EnforcementEvaluateResponse)
    async def enforcement_evaluate(
        payload: EnforcementEvaluateRequest,
    ) -> EnforcementEvaluateResponse:
        start = time.perf_counter()
        obs = ViolationObservation(
            zone_id=payload.zone_id,
            plate_text=payload.plate_text,
            country_code=payload.country_code,
            timestamp_ms=payload.timestamp_ms,
            confidence=payload.confidence,
            frame_indices=payload.frame_indices,
            signal_phase=payload.signal_phase,
            signal_elapsed_ms=payload.signal_elapsed_ms,
            speed_kmh=payload.speed_kmh,
        )
        ticket = state.enforcement.evaluate(obs)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/enforcement/evaluate", 200, elapsed_ms)
        return EnforcementEvaluateResponse(issued=(ticket is not None), ticket=ticket)

    @router.get("/v1/enforcement/tickets", response_model=EnforcementTicketsResponse)
    async def enforcement_tickets() -> EnforcementTicketsResponse:
        tickets = tuple(state.enforcement.tickets())
        state.metrics.record_request("/v1/enforcement/tickets", 200, 0.1)
        return EnforcementTicketsResponse(tickets=tickets, count=len(tickets))

    @router.get("/v1/enforcement/summary", response_model=EnforcementSummary)
    async def enforcement_summary() -> EnforcementSummary:
        summary = state.enforcement.summary()
        state.metrics.record_request("/v1/enforcement/summary", 200, 0.1)
        return summary

    @router.get("/v1/cameras", response_model=CameraListResponse)
    async def list_cameras() -> CameraListResponse:
        cameras = state.cameras.list_cameras()
        state.metrics.record_request("/v1/cameras", 200, 0.1)
        return CameraListResponse(cameras=cameras, count=len(cameras))

    @router.post("/v1/cameras", response_model=CameraStreamConfig)
    async def register_camera(payload: CameraRegisterRequest) -> CameraStreamConfig:
        start = time.perf_counter()
        registered = state.cameras.register_camera(
            CameraStreamConfig(
                camera_id=payload.camera_id,
                name=payload.name,
                stream_url=payload.stream_url,
                gate_direction=payload.gate_direction,
                auto_barrier=payload.auto_barrier,
                enabled=payload.enabled,
                country_code=payload.country_code,
            )
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/cameras", 200, elapsed_ms)
        return registered

    @router.get("/v1/cameras/history", response_model=CameraHistoryResponse)
    async def list_camera_dispatch_history(limit: int = 20) -> CameraHistoryResponse:
        if limit < 1:
            raise InvalidInputError("limit must be >= 1", details={"limit": limit})
        events = state.cameras.recent_dispatches(limit=limit)
        state.metrics.record_request("/v1/cameras/history", 200, 0.1)
        return CameraHistoryResponse(events=events, count=len(events))

    @router.get("/v1/cameras/wall", response_model=CameraWallResponse)
    async def camera_monitoring_wall() -> CameraWallResponse:
        cams = state.cameras.list_cameras()
        dispatches = state.cameras.recent_dispatches(limit=200)
        latest_by_cam = {}
        for ev in dispatches:
            latest_by_cam[ev.camera_id] = ev
        tamper_alerted = set(state.tamper.alerted_cameras())
        tiles = tuple(
            CameraWallTile(
                camera_id=cam.camera_id,
                name=cam.name,
                gate_direction=cam.gate_direction,
                country_code=cam.country_code,
                enabled=cam.enabled,
                last_plate=(
                    latest_by_cam[cam.camera_id].plate_text
                    if cam.camera_id in latest_by_cam
                    else None
                ),
                last_action=(
                    latest_by_cam[cam.camera_id].barrier_action
                    if cam.camera_id in latest_by_cam
                    else None
                ),
                last_timestamp_ms=(
                    latest_by_cam[cam.camera_id].timestamp_ms
                    if cam.camera_id in latest_by_cam
                    else None
                ),
                tamper_alert=(cam.camera_id in tamper_alerted),
            )
            for cam in cams
        )
        state.metrics.record_request("/v1/cameras/wall", 200, 0.1)
        return CameraWallResponse(tiles=tiles, count=len(tiles))

    @router.delete("/v1/cameras/{camera_id}", response_model=CameraRemoveResponse)
    async def remove_camera(camera_id: str) -> CameraRemoveResponse:
        removed = state.cameras.remove_camera(camera_id)
        state.metrics.record_request("/v1/cameras/{camera_id}", 200, 0.1)
        return CameraRemoveResponse(camera_id=camera_id, removed=removed)

    @router.post("/v1/cameras/{camera_id}/trigger", response_model=CameraDispatchResult)
    async def trigger_camera_plate(
        camera_id: str,
        payload: CameraTriggerPlateRequest,
    ) -> CameraDispatchResult:
        start = time.perf_counter()
        result = state.cameras.dispatch_plate_event(
            camera_id,
            payload.plate_text,
            timestamp_ms=payload.timestamp_ms,
            parking=state.parking,
            watchlist=state.watchlist,
            country_code=payload.country_code,
        )
        if result.parking_decision is not None:
            state.gate_bridge.dispatch_decision(
                result.parking_decision,
                direction=result.gate_direction,
                plate_text=result.plate_text,
            )
        state.event_hub.publish(
            event_type="camera_trigger",
            plate_text=result.plate_text,
            country_code=payload.country_code or "TR",
            summary=f"[{result.camera_name}] {result.plate_text} -> {result.barrier_action}",
            severity="alert" if result.watchlist_categories else "info",
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/cameras/{camera_id}/trigger", 200, elapsed_ms)
        return result

    @router.post("/v1/cameras/{camera_id}/scan-frame", response_model=CameraFrameScanResponse)
    async def scan_camera_frame(
        camera_id: str,
        payload: CameraFrameScanRequest,
    ) -> CameraFrameScanResponse:
        start = time.perf_counter()
        cfg = state.cameras.get_camera(camera_id)
        raw_bytes = decode_base64_payload(
            payload.image_base64,
            payload.mime_type,
            state.config,
        )
        runner = state.resolve_pipeline()
        result, cached = await run_in_threadpool(
            predict_bytes_with_optional_country,
            runner,
            raw_bytes,
            cfg.country_code,
        )
        state.persist_audit_if_needed(
            runner=runner,
            raw_bytes=raw_bytes,
            result=result,
            country_code=cfg.country_code,
            cached=cached,
        )
        dispatch: CameraDispatchResult | None = None
        if result.plates:
            top_plate = result.plates[0]
            dispatch = state.cameras.dispatch_plate_event(
                camera_id,
                top_plate.plate_text,
                timestamp_ms=payload.timestamp_ms,
                parking=state.parking,
                watchlist=state.watchlist,
                country_code=top_plate.country_code,
            )
            state.event_hub.publish(
                event_type="camera_scan",
                plate_text=top_plate.plate_text,
                country_code=top_plate.country_code,
                summary=f"[{cfg.name}] {top_plate.plate_text} -> {dispatch.barrier_action}",
                severity="alert" if dispatch.watchlist_categories else "ok",
            )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/cameras/{camera_id}/scan-frame", 200, elapsed_ms)
        return CameraFrameScanResponse(
            camera_id=cfg.camera_id,
            plates=result.plates,
            dispatch=dispatch,
            latency_ms=round(elapsed_ms, 4),
        )

    @router.get("/v1/vehicles/{plate_text}/profile", response_model=VehicleProfileResponse)
    async def get_vehicle_profile(
        plate_text: str,
        country_code: str = "TR",
    ) -> VehicleProfileResponse:
        start = time.perf_counter()
        code = country_code.strip().upper()
        profile = get_country_profile(code)
        norm = profile.normalize(unquote(plate_text))
        if len(norm) < 2:
            raise InvalidInputError(
                "Normalized plate_text must contain at least 2 characters",
                details={"plate_text": plate_text, "country_code": code},
            )
        wl_matches = state.watchlist.check(norm, country_code=code)
        active_parking = next(
            (
                s
                for s in state.parking.active_sessions()
                if s.plate_text == norm and s.country_code == code
            ),
            None,
        )
        closed_matching = [
            s
            for s in state.parking.closed_sessions()
            if s.plate_text == norm and s.country_code == code
        ]
        total_spent = round(sum(s.fee_amount for s in closed_matching), 2)
        subscription = next(
            (
                sub
                for sub in state.parking.list_subscriptions()
                if sub.plate_text == norm and sub.country_code == code
            ),
            None,
        )
        visitor_pass = next(
            (
                vp
                for vp in state.parking.list_visitor_passes()
                if vp.plate_text == norm and vp.country_code == code
            ),
            None,
        )
        toll_account = state.toll.get_account(norm, country_code=code)
        tickets = tuple(
            t
            for t in state.enforcement.tickets()
            if t.plate_text == norm and t.country_code == code
        )
        try:
            journey_rep = state.journey.build_journey(norm, country_code=code)
            sightings_count = journey_rep.sightings_count
            visited_cameras = journey_rep.visited_camera_ids
        except InvalidInputError:
            sightings_count = 0
            visited_cameras = ()
        recent_audit = tuple(
            search_audit_records(
                state.storage.list_records(limit=500),
                norm,
                country_code=code,
                limit=25,
            )
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request("/v1/vehicles/{plate_text}/profile", 200, elapsed_ms)
        return VehicleProfileResponse(
            plate_text=norm,
            country_code=code,
            watchlist_matches=wl_matches,
            active_parking=active_parking,
            closed_parking_count=len(closed_matching),
            total_parking_spent=total_spent,
            subscription=subscription,
            visitor_pass=visitor_pass,
            toll_account=toll_account,
            enforcement_tickets=tickets,
            journey_sightings_count=sightings_count,
            visited_camera_ids=visited_cameras,
            recent_audit=recent_audit,
        )

    @router.get("/v1/shifts", response_model=ShiftsListResponse)
    async def list_operator_shifts(limit: int = 30) -> ShiftsListResponse:
        if limit < 1:
            raise InvalidInputError("limit must be >= 1", details={"limit": limit})
        shifts = state.shifts.list_shifts(limit=limit)
        state.metrics.record_request("/v1/shifts", 200, 0.1)
        return ShiftsListResponse(shifts=shifts, count=len(shifts))

    @router.post("/v1/shifts/open", response_model=OperatorShiftRecord)
    async def open_operator_shift(payload: ShiftOpenRequest) -> OperatorShiftRecord:
        rec = state.shifts.open_shift(
            payload.operator_username,
            opening_cash=payload.opening_cash,
            note=payload.note,
            timestamp_ms=payload.timestamp_ms,
        )
        state.event_hub.publish(
            event_type="shift_open",
            summary=f"Shift opened: {rec.shift_id} ({rec.operator_username})",
            severity="info",
        )
        state.metrics.record_request("/v1/shifts/open", 200, 0.1)
        return rec

    @router.post("/v1/shifts/{shift_id}/close", response_model=ShiftZReport)
    async def close_operator_shift(
        shift_id: str,
        payload: ShiftCloseRequest,
    ) -> ShiftZReport:
        report = state.shifts.close_shift(
            shift_id,
            parking=state.parking,
            closing_note=payload.closing_note,
            timestamp_ms=payload.timestamp_ms,
        )
        state.event_hub.publish(
            event_type="shift_close",
            summary=(
                f"Shift closed: {report.shift.shift_id} "
                f"({report.shift.collected_revenue:.2f} {report.shift.currency})"
            ),
            severity="ok",
        )
        state.plugins.dispatch(
            "shift_closed",
            {
                "shift_id": report.shift.shift_id,
                "operator_username": report.shift.operator_username,
                "collected_revenue": report.shift.collected_revenue,
                "currency": report.shift.currency,
            },
        )
        state.metrics.record_request("/v1/shifts/{shift_id}/close", 200, 0.1)
        return report

    @router.get("/v1/shifts/performance", response_model=ShiftPerformanceResponse)
    async def operator_shift_performance() -> ShiftPerformanceResponse:
        shifts = state.shifts.list_shifts(limit=500)
        grouped: dict[str, dict[str, float | int]] = {}
        for sh in shifts:
            bucket = grouped.setdefault(
                sh.operator_username,
                {
                    "shifts_count": 0,
                    "open_shifts_count": 0,
                    "closed_shifts_count": 0,
                    "entries_count": 0,
                    "exits_count": 0,
                    "total_collected_revenue": 0.0,
                },
            )
            bucket["shifts_count"] = int(bucket["shifts_count"]) + 1
            if sh.is_open:
                bucket["open_shifts_count"] = int(bucket["open_shifts_count"]) + 1
            else:
                bucket["closed_shifts_count"] = int(bucket["closed_shifts_count"]) + 1
            bucket["entries_count"] = int(bucket["entries_count"]) + int(sh.entries_count)
            bucket["exits_count"] = int(bucket["exits_count"]) + int(sh.exits_count)
            bucket["total_collected_revenue"] = round(
                float(bucket["total_collected_revenue"]) + float(sh.collected_revenue),
                2,
            )

        items: list[OperatorShiftPerformanceItem] = []
        for username, b in sorted(
            grouped.items(),
            key=lambda kv: (-float(kv[1]["total_collected_revenue"]), kv[0]),
        ):
            cnt = int(b["shifts_count"])
            rev = float(b["total_collected_revenue"])
            items.append(
                OperatorShiftPerformanceItem(
                    operator_username=username,
                    shifts_count=cnt,
                    open_shifts_count=int(b["open_shifts_count"]),
                    closed_shifts_count=int(b["closed_shifts_count"]),
                    entries_count=int(b["entries_count"]),
                    exits_count=int(b["exits_count"]),
                    total_collected_revenue=rev,
                    avg_shift_revenue=round(rev / max(1, cnt), 2),
                    currency="TRY",
                )
            )
        state.metrics.record_request("/v1/shifts/performance", 200, 0.1)
        return ShiftPerformanceResponse(
            operators=tuple(items),
            total_shifts=len(shifts),
            total_collected_revenue=round(sum(s.collected_revenue for s in shifts), 2),
            active_parking_count=state.parking.occupancy_count,
            total_parking_revenue=state.parking.total_revenue(),
            currency="TRY",
        )

    @router.get("/v1/gate/hardware/status", response_model=GateHardwareStatusResponse)
    async def gate_hardware_status(limit: int = 20) -> GateHardwareStatusResponse:
        if limit < 1:
            raise InvalidInputError("limit must be >= 1", details={"limit": limit})
        hist = state.gate_bridge.history(limit=limit)
        state.metrics.record_request("/v1/gate/hardware/status", 200, 0.1)
        return GateHardwareStatusResponse(
            config=state.gate_bridge.get_config(),
            led=state.gate_bridge.current_display(),
            history=hist,
            history_count=len(hist),
        )

    @router.post("/v1/gate/hardware/config", response_model=GateBridgeConfig)
    async def gate_hardware_update_config(
        payload: GateHardwareConfigRequest,
    ) -> GateBridgeConfig:
        updated = state.gate_bridge.update_config(
            GateBridgeConfig(
                relay_url=payload.relay_url,
                dry_run=payload.dry_run,
                pulse_duration_ms=payload.pulse_duration_ms,
                timeout_seconds=payload.timeout_seconds,
            )
        )
        state.metrics.record_request("/v1/gate/hardware/config", 200, 0.1)
        return updated

    @router.post("/v1/gate/hardware/pulse", response_model=GateRelayDispatchRecord)
    async def gate_hardware_manual_pulse(
        payload: GateHardwarePulseRequest,
    ) -> GateRelayDispatchRecord:
        record = await run_in_threadpool(
            state.gate_bridge.manual_pulse,
            line_1=payload.line_1,
            line_2=payload.line_2,
        )
        state.event_hub.publish(
            event_type="gate_pulse",
            summary=f"Gate pulse: {record.led.line_1} / {record.led.line_2}",
            severity="ok" if record.delivered else "warn",
        )
        state.metrics.record_request("/v1/gate/hardware/pulse", 200, 0.1)
        return record

    @router.get("/v1/valet/tickets", response_model=ValetTicketsListResponse)
    async def list_valet_tickets(
        status: ValetStatus | None = None,
        limit: int = 50,
    ) -> ValetTicketsListResponse:
        items = state.valet.list_tickets(status=status, limit=limit)
        state.metrics.record_request("/v1/valet/tickets", 200, 0.1)
        return ValetTicketsListResponse(tickets=items, count=len(items))

    @router.post("/v1/valet/check-in", response_model=ValetTicket)
    async def valet_check_in(payload: ValetCheckInRequest) -> ValetTicket:
        rec = state.valet.check_in(
            plate_text=payload.plate_text,
            country_code=payload.country_code,
            key_slot=payload.key_slot,
            park_spot=payload.park_spot,
            driver_name=payload.driver_name,
            customer_phone=payload.customer_phone,
        )
        state.metrics.record_request("/v1/valet/check-in", 200, 0.1)
        return rec

    @router.post("/v1/valet/{valet_id}/request", response_model=ValetTicket)
    async def valet_request_retrieval(valet_id: str) -> ValetTicket:
        rec = state.valet.request_retrieval(valet_id)
        state.metrics.record_request("/v1/valet/{valet_id}/request", 200, 0.1)
        return rec

    @router.post("/v1/valet/{valet_id}/deliver", response_model=ValetTicket)
    async def valet_mark_delivered(valet_id: str) -> ValetTicket:
        rec = state.valet.mark_delivered(valet_id)
        state.metrics.record_request("/v1/valet/{valet_id}/deliver", 200, 0.1)
        return rec

    @router.get("/v1/sites", response_model=SitesListResponse)
    async def list_parking_sites() -> SitesListResponse:
        sites = _resolve_sites(state).list_sites()
        state.metrics.record_request("/v1/sites", 200, 0.1)
        return SitesListResponse(sites=sites, count=len(sites))

    @router.post("/v1/sites", response_model=ParkingSite)
    async def create_parking_site(payload: SiteCreateRequest) -> ParkingSite:
        site = _resolve_sites(state).create_site(
            site_id=payload.site_id,
            name=payload.name,
            address=payload.address,
            capacity=payload.capacity,
            timezone=payload.timezone,
            currency=payload.currency,
        )
        state.metrics.record_request("/v1/sites", 200, 0.1)
        return site

    @router.delete("/v1/sites/{site_id}", response_model=SiteDeleteResponse)
    async def delete_parking_site(site_id: str) -> SiteDeleteResponse:
        deleted = _resolve_sites(state).delete_site(site_id)
        state.metrics.record_request("/v1/sites/{site_id}", 200, 0.1)
        return SiteDeleteResponse(site_id=site_id, deleted=deleted)

    @router.get("/v1/sites/{site_id}/summary", response_model=SiteSummaryReport)
    async def parking_site_summary(site_id: str) -> SiteSummaryReport:
        summary = _resolve_sites(state).get_site_summary(site_id)
        state.metrics.record_request("/v1/sites/{site_id}/summary", 200, 0.1)
        return summary

    @router.get("/v1/sites/{site_id}/watchlist", response_model=SiteWatchlistResponse)
    async def list_site_watchlist_entries(site_id: str) -> SiteWatchlistResponse:
        entries = _resolve_sites(state).list_site_watchlist(site_id)
        state.metrics.record_request("/v1/sites/{site_id}/watchlist", 200, 0.1)
        return SiteWatchlistResponse(site_id=site_id, entries=entries, count=len(entries))

    @router.post("/v1/sites/{site_id}/watchlist", response_model=TenantWatchlistEntry)
    async def upsert_site_watchlist_entry(
        site_id: str,
        payload: SiteWatchlistUpsertRequest,
    ) -> TenantWatchlistEntry:
        entry = _resolve_sites(state).upsert_site_watchlist(
            site_id=site_id,
            plate_text=payload.plate_text,
            country_code=payload.country_code,
            category=payload.category,
            reason=payload.reason,
        )
        state.metrics.record_request("/v1/sites/{site_id}/watchlist", 200, 0.1)
        return entry

    @router.delete(
        "/v1/sites/{site_id}/watchlist/{plate_text}",
        response_model=SiteWatchlistRemoveResponse,
    )
    async def delete_site_watchlist_entry(
        site_id: str,
        plate_text: str,
    ) -> SiteWatchlistRemoveResponse:
        clean_plate = unquote(plate_text).strip().upper()
        removed = _resolve_sites(state).remove_site_watchlist(site_id, clean_plate)
        state.metrics.record_request("/v1/sites/{site_id}/watchlist/{plate_text}", 200, 0.1)
        return SiteWatchlistRemoveResponse(
            site_id=site_id,
            plate_text=clean_plate,
            removed=removed,
        )

    return router


__all__ = ["build_domain_router"]
