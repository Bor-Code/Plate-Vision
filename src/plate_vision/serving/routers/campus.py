from fastapi import APIRouter

from plate_vision.serving.abandoned import (
    AbandonedSummary,
    AbandonedVehicleCase,
    AbandonedVehicleTracker,
)
from plate_vision.serving.accessibility import (
    AccessibilityAssistanceManager,
    AccessibilitySummary,
    AssistanceRequestRecord,
)
from plate_vision.serving.bay_sharing import (
    BayScheduleAllocation,
    BaySharingSummary,
    SharedBayScheduler,
)
from plate_vision.serving.deliveries import (
    DeliveryBoardSummary,
    DeliveryFastPass,
    DeliveryFastPassManager,
)
from plate_vision.serving.disputes import (
    FeeDisputeManager,
    FeeDisputeRecord,
    FeeDisputeSummary,
)
from plate_vision.serving.environment import (
    FloorEnvironmentReading,
    FloorEnvironmentStatus,
    GarageEnvironmentMonitor,
    GarageEnvironmentSummary,
)
from plate_vision.serving.schemas import (
    AbandonedCaseCreateRequest,
    AbandonedStageUpdateRequest,
    AccessibilityCreateRequest,
    AccessibilityUpdateRequest,
    AirReadingCreateRequest,
    BayAllocationCreateRequest,
    BayAllocationDeleteResponse,
    DeliveryPassCreateRequest,
    FeeDisputeCreateRequest,
    FeeDisputeResolveRequest,
    VentilationModeUpdateRequest,
)
from plate_vision.serving.state import ServingState


def _resolve_deliveries(state: ServingState) -> DeliveryFastPassManager:
    if state.deliveries is None:
        state.deliveries = DeliveryFastPassManager(state.db_engine)
    return state.deliveries


def _resolve_bay_sharing(state: ServingState) -> SharedBayScheduler:
    if state.bay_sharing is None:
        state.bay_sharing = SharedBayScheduler(state.db_engine)
    return state.bay_sharing


def _resolve_disputes(state: ServingState) -> FeeDisputeManager:
    if state.disputes is None:
        state.disputes = FeeDisputeManager(state.db_engine)
    return state.disputes


def _resolve_environment(state: ServingState) -> GarageEnvironmentMonitor:
    if state.environment is None:
        state.environment = GarageEnvironmentMonitor(state.db_engine)
    return state.environment


def _resolve_abandoned(state: ServingState) -> AbandonedVehicleTracker:
    if state.abandoned is None:
        state.abandoned = AbandonedVehicleTracker(state.db_engine)
    return state.abandoned


def _resolve_accessibility(state: ServingState) -> AccessibilityAssistanceManager:
    if state.accessibility is None:
        state.accessibility = AccessibilityAssistanceManager(state.db_engine)
    return state.accessibility


def build_campus_router(state: ServingState) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/campus/deliveries", response_model=DeliveryBoardSummary)
    async def list_delivery_passes(limit: int = 50) -> DeliveryBoardSummary:
        result = _resolve_deliveries(state).summary(limit=limit)
        state.metrics.record_request("/v1/campus/deliveries", 200, 0.1)
        return result

    @router.post("/v1/campus/deliveries", response_model=DeliveryFastPass)
    async def issue_delivery_pass(payload: DeliveryPassCreateRequest) -> DeliveryFastPass:
        item = _resolve_deliveries(state).issue_pass(
            plate_text=payload.plate_text,
            company_name=payload.company_name,
            delivery_type=payload.delivery_type,
            target_block=payload.target_block,
            allowed_minutes=payload.allowed_minutes,
        )
        state.metrics.record_request("/v1/campus/deliveries", 200, 0.1)
        return item

    @router.post("/v1/campus/deliveries/{pass_id}/complete", response_model=DeliveryFastPass)
    async def complete_delivery_pass(pass_id: str) -> DeliveryFastPass:
        item = _resolve_deliveries(state).complete_pass(pass_id)
        state.metrics.record_request("/v1/campus/deliveries/complete", 200, 0.1)
        return item

    @router.get("/v1/campus/bay-sharing", response_model=BaySharingSummary)
    async def list_bay_allocations(
        slot_id: str | None = None,
        limit: int = 60,
    ) -> BaySharingSummary:
        result = _resolve_bay_sharing(state).summary(slot_id=slot_id, limit=limit)
        state.metrics.record_request("/v1/campus/bay-sharing", 200, 0.1)
        return result

    @router.post("/v1/campus/bay-sharing", response_model=BayScheduleAllocation)
    async def create_bay_allocation(
        payload: BayAllocationCreateRequest,
    ) -> BayScheduleAllocation:
        rec = _resolve_bay_sharing(state).create_allocation(
            slot_id=payload.slot_id,
            plate_text=payload.plate_text,
            role=payload.role,
            day_of_week=payload.day_of_week,
            start_hour=payload.start_hour,
            end_hour=payload.end_hour,
        )
        state.metrics.record_request("/v1/campus/bay-sharing", 200, 0.1)
        return rec

    @router.delete(
        "/v1/campus/bay-sharing/{allocation_id}",
        response_model=BayAllocationDeleteResponse,
    )
    async def delete_bay_allocation(allocation_id: str) -> BayAllocationDeleteResponse:
        deleted = _resolve_bay_sharing(state).delete_allocation(allocation_id)
        state.metrics.record_request("/v1/campus/bay-sharing", 200, 0.1)
        return BayAllocationDeleteResponse(allocation_id=allocation_id, deleted=deleted)

    @router.get("/v1/campus/disputes", response_model=FeeDisputeSummary)
    async def list_fee_disputes(
        status: str | None = None,
        limit: int = 50,
    ) -> FeeDisputeSummary:
        result = _resolve_disputes(state).summary(status=status, limit=limit)
        state.metrics.record_request("/v1/campus/disputes", 200, 0.1)
        return result

    @router.post("/v1/campus/disputes", response_model=FeeDisputeRecord)
    async def open_fee_dispute(payload: FeeDisputeCreateRequest) -> FeeDisputeRecord:
        rec = _resolve_disputes(state).open_dispute(
            plate_text=payload.plate_text,
            reason=payload.reason,
            charged_amount=payload.charged_amount,
            requested_refund=payload.requested_refund,
            description=payload.description,
        )
        state.metrics.record_request("/v1/campus/disputes", 200, 0.1)
        return rec

    @router.post(
        "/v1/admin/campus/disputes/{dispute_id}/resolve",
        response_model=FeeDisputeRecord,
    )
    async def admin_resolve_fee_dispute(
        dispute_id: str,
        payload: FeeDisputeResolveRequest,
    ) -> FeeDisputeRecord:
        rec = _resolve_disputes(state).resolve_dispute(
            dispute_id,
            status=payload.status,
            approved_refund=payload.approved_refund,
            reviewer=payload.reviewer,
            resolution_note=payload.resolution_note,
        )
        state.metrics.record_request("/v1/admin/campus/disputes/resolve", 200, 0.1)
        return rec

    @router.get("/v1/campus/environment", response_model=GarageEnvironmentSummary)
    async def get_garage_environment(limit: int = 40) -> GarageEnvironmentSummary:
        result = _resolve_environment(state).summary(limit=limit)
        state.metrics.record_request("/v1/campus/environment", 200, 0.1)
        return result

    @router.post("/v1/campus/environment/readings", response_model=FloorEnvironmentReading)
    async def record_air_quality_reading(
        payload: AirReadingCreateRequest,
    ) -> FloorEnvironmentReading:
        reading = _resolve_environment(state).record_reading(
            floor=payload.floor,
            co_ppm=payload.co_ppm,
            temperature_c=payload.temperature_c,
            humidity_pct=payload.humidity_pct,
        )
        state.metrics.record_request("/v1/campus/environment/readings", 200, 0.1)
        return reading

    @router.post(
        "/v1/admin/campus/environment/{floor}/ventilation",
        response_model=FloorEnvironmentStatus,
    )
    async def admin_set_ventilation_mode(
        floor: str,
        payload: VentilationModeUpdateRequest,
    ) -> FloorEnvironmentStatus:
        status = _resolve_environment(state).set_ventilation_mode(
            floor,
            mode=payload.mode,
            lighting_pct=payload.lighting_pct,
        )
        state.metrics.record_request("/v1/admin/campus/environment/ventilation", 200, 0.1)
        return status

    @router.get("/v1/campus/abandoned", response_model=AbandonedSummary)
    async def list_abandoned_cases(
        stage: str | None = None,
        limit: int = 50,
    ) -> AbandonedSummary:
        result = _resolve_abandoned(state).summary(stage=stage, limit=limit)
        state.metrics.record_request("/v1/campus/abandoned", 200, 0.1)
        return result

    @router.post("/v1/campus/abandoned", response_model=AbandonedVehicleCase)
    async def flag_abandoned_vehicle(
        payload: AbandonedCaseCreateRequest,
    ) -> AbandonedVehicleCase:
        rec = _resolve_abandoned(state).flag_vehicle(
            plate_text=payload.plate_text,
            location_slot=payload.location_slot,
            days_parked=payload.days_parked,
            notes=payload.notes,
        )
        state.metrics.record_request("/v1/campus/abandoned", 200, 0.1)
        return rec

    @router.post(
        "/v1/campus/abandoned/{case_id}/stage",
        response_model=AbandonedVehicleCase,
    )
    async def advance_abandoned_case(
        case_id: str,
        payload: AbandonedStageUpdateRequest,
    ) -> AbandonedVehicleCase:
        rec = _resolve_abandoned(state).advance_case(
            case_id,
            stage=payload.stage,
            notes=payload.notes,
        )
        state.metrics.record_request("/v1/campus/abandoned/stage", 200, 0.1)
        return rec

    @router.get("/v1/campus/accessibility", response_model=AccessibilitySummary)
    async def list_accessibility_requests(
        status: str | None = None,
        limit: int = 50,
    ) -> AccessibilitySummary:
        result = _resolve_accessibility(state).summary(status=status, limit=limit)
        state.metrics.record_request("/v1/campus/accessibility", 200, 0.1)
        return result

    @router.post("/v1/campus/accessibility", response_model=AssistanceRequestRecord)
    async def create_accessibility_request(
        payload: AccessibilityCreateRequest,
    ) -> AssistanceRequestRecord:
        rec = _resolve_accessibility(state).create_request(
            plate_text=payload.plate_text,
            need_type=payload.need_type,
            location=payload.location,
            notes=payload.notes,
        )
        state.metrics.record_request("/v1/campus/accessibility", 200, 0.1)
        return rec

    @router.post(
        "/v1/campus/accessibility/{request_id}/status",
        response_model=AssistanceRequestRecord,
    )
    async def update_accessibility_request(
        request_id: str,
        payload: AccessibilityUpdateRequest,
    ) -> AssistanceRequestRecord:
        rec = _resolve_accessibility(state).update_request(
            request_id,
            status=payload.status,
            attendant=payload.attendant,
            assigned_bay=payload.assigned_bay,
        )
        state.metrics.record_request("/v1/campus/accessibility/status", 200, 0.1)
        return rec

    return router


__all__ = ["build_campus_router"]
