from fastapi import APIRouter

from plate_vision.serving.car_wash import CarWashManager, CarWashOrder, CarWashQueueSummary
from plate_vision.serving.emergency import EmergencyEvacuationManager, EmergencyModeState
from plate_vision.serving.ev_charging import (
    EvChargerBay,
    EvChargingManager,
    EvChargingSession,
    EvStationSummary,
)
from plate_vision.serving.inspections import (
    InspectionAndLostFoundManager,
    InspectionsAndLostFoundSummary,
    LostFoundItem,
    VehicleIntakeInspection,
)
from plate_vision.serving.schemas import (
    CarWashOrderCreateRequest,
    CarWashStatusUpdateRequest,
    EmergencyActivateRequest,
    EmergencyDeactivateRequest,
    EvChargerUpdateRequest,
    EvSessionStartRequest,
    EvSessionStopRequest,
    LostFoundCreateRequest,
    LostFoundStatusUpdateRequest,
    SlotAssignRequest,
    SlotSearchResponse,
    SlotStatusUpdateRequest,
    VehicleInspectionCreateRequest,
    VoucherCreateRequest,
    VoucherRedeemRequest,
    VoucherToggleRequest,
)
from plate_vision.serving.slot_map import ParkingSlot, ParkingSlotMapManager, SlotMapSummary
from plate_vision.serving.state import ServingState
from plate_vision.serving.vouchers import (
    ParkingVoucher,
    ParkingVoucherManager,
    VoucherRedemptionRecord,
    VoucherSystemSummary,
)


def _resolve_slot_map(state: ServingState) -> ParkingSlotMapManager:
    if state.slot_map is None:
        state.slot_map = ParkingSlotMapManager(state.db_engine)
    return state.slot_map


def _resolve_ev_charging(state: ServingState) -> EvChargingManager:
    if state.ev_charging is None:
        state.ev_charging = EvChargingManager(state.db_engine)
    return state.ev_charging


def _resolve_car_wash(state: ServingState) -> CarWashManager:
    if state.car_wash is None:
        state.car_wash = CarWashManager(state.db_engine)
    return state.car_wash


def _resolve_vouchers(state: ServingState) -> ParkingVoucherManager:
    if state.vouchers is None:
        state.vouchers = ParkingVoucherManager(state.db_engine)
    return state.vouchers


def _resolve_emergency(state: ServingState) -> EmergencyEvacuationManager:
    if state.emergency is None:
        state.emergency = EmergencyEvacuationManager(state.db_engine)
    return state.emergency


def _resolve_inspections(state: ServingState) -> InspectionAndLostFoundManager:
    if state.inspections is None:
        state.inspections = InspectionAndLostFoundManager(state.db_engine)
    return state.inspections


def build_facility_router(state: ServingState) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/facility/slots", response_model=SlotMapSummary)
    async def list_facility_slots(
        floor: str | None = None,
        status: str | None = None,
    ) -> SlotMapSummary:
        result = _resolve_slot_map(state).list_slots(floor=floor, status=status)
        state.metrics.record_request("/v1/facility/slots", 200, 0.1)
        return result

    @router.get("/v1/facility/slots/find", response_model=SlotSearchResponse)
    async def find_facility_slot_by_plate(plate: str = "") -> SlotSearchResponse:
        matches = _resolve_slot_map(state).find_plate(plate)
        state.metrics.record_request("/v1/facility/slots/find", 200, 0.1)
        return SlotSearchResponse(query=plate.strip().upper(), matches=matches, count=len(matches))

    @router.post("/v1/facility/slots/{slot_id}/assign", response_model=ParkingSlot)
    async def assign_facility_slot(slot_id: str, payload: SlotAssignRequest) -> ParkingSlot:
        slot = _resolve_slot_map(state).assign_slot(
            slot_id,
            payload.plate_text,
            status=payload.status,
        )
        state.metrics.record_request("/v1/facility/slots/assign", 200, 0.1)
        return slot

    @router.post("/v1/facility/slots/{slot_id}/release", response_model=ParkingSlot)
    async def release_facility_slot(slot_id: str) -> ParkingSlot:
        slot = _resolve_slot_map(state).release_slot(slot_id)
        state.metrics.record_request("/v1/facility/slots/release", 200, 0.1)
        return slot

    @router.post("/v1/admin/facility/slots/{slot_id}/status", response_model=ParkingSlot)
    async def admin_update_slot_status(
        slot_id: str,
        payload: SlotStatusUpdateRequest,
    ) -> ParkingSlot:
        slot = _resolve_slot_map(state).set_slot_status(
            slot_id,
            payload.status,
            plate_text=payload.plate_text,
        )
        state.metrics.record_request("/v1/admin/facility/slots/status", 200, 0.1)
        return slot

    @router.get("/v1/facility/ev/status", response_model=EvStationSummary)
    async def get_ev_station_status(limit: int = 30) -> EvStationSummary:
        result = _resolve_ev_charging(state).summary(limit=limit)
        state.metrics.record_request("/v1/facility/ev/status", 200, 0.1)
        return result

    @router.post("/v1/facility/ev/sessions/start", response_model=EvChargingSession)
    async def start_ev_session(payload: EvSessionStartRequest) -> EvChargingSession:
        sess = _resolve_ev_charging(state).start_session(payload.charger_id, payload.plate_text)
        state.metrics.record_request("/v1/facility/ev/sessions/start", 200, 0.1)
        return sess

    @router.post("/v1/facility/ev/sessions/{session_id}/stop", response_model=EvChargingSession)
    async def stop_ev_session(
        session_id: str,
        payload: EvSessionStopRequest,
    ) -> EvChargingSession:
        sess = _resolve_ev_charging(state).stop_session(
            session_id,
            kwh_delivered=payload.kwh_delivered,
            idle_minutes=payload.idle_minutes,
        )
        state.metrics.record_request("/v1/facility/ev/sessions/stop", 200, 0.1)
        return sess

    @router.post("/v1/admin/facility/ev/chargers/{charger_id}", response_model=EvChargerBay)
    async def admin_update_ev_charger(
        charger_id: str,
        payload: EvChargerUpdateRequest,
    ) -> EvChargerBay:
        bay = _resolve_ev_charging(state).update_charger(
            charger_id,
            status=payload.status,
            rate_per_kwh=payload.rate_per_kwh,
            idle_fee_per_min=payload.idle_fee_per_min,
        )
        state.metrics.record_request("/v1/admin/facility/ev/chargers", 200, 0.1)
        return bay

    @router.get("/v1/facility/wash/orders", response_model=CarWashQueueSummary)
    async def list_car_wash_orders(
        status: str | None = None,
        limit: int = 50,
    ) -> CarWashQueueSummary:
        result = _resolve_car_wash(state).summary(status=status, limit=limit)
        state.metrics.record_request("/v1/facility/wash/orders", 200, 0.1)
        return result

    @router.post("/v1/facility/wash/orders", response_model=CarWashOrder)
    async def create_car_wash_order(payload: CarWashOrderCreateRequest) -> CarWashOrder:
        order = _resolve_car_wash(state).create_order(
            payload.plate_text,
            payload.package_code,
            notes=payload.notes,
        )
        state.metrics.record_request("/v1/facility/wash/orders", 200, 0.1)
        return order

    @router.post("/v1/facility/wash/orders/{order_id}/status", response_model=CarWashOrder)
    async def update_car_wash_order_status(
        order_id: str,
        payload: CarWashStatusUpdateRequest,
    ) -> CarWashOrder:
        order = _resolve_car_wash(state).advance_status(order_id, payload.status)
        state.metrics.record_request("/v1/facility/wash/orders/status", 200, 0.1)
        return order

    @router.get("/v1/facility/vouchers", response_model=VoucherSystemSummary)
    async def list_facility_vouchers(limit: int = 30) -> VoucherSystemSummary:
        result = _resolve_vouchers(state).summary(limit=limit)
        state.metrics.record_request("/v1/facility/vouchers", 200, 0.1)
        return result

    @router.post("/v1/admin/facility/vouchers", response_model=ParkingVoucher)
    async def admin_create_voucher(payload: VoucherCreateRequest) -> ParkingVoucher:
        voucher = _resolve_vouchers(state).create_voucher(
            code=payload.code,
            partner_name=payload.partner_name,
            discount_type=payload.discount_type,
            discount_value=payload.discount_value,
            max_uses=payload.max_uses,
            expires_epoch_ms=payload.expires_epoch_ms,
        )
        state.metrics.record_request("/v1/admin/facility/vouchers", 200, 0.1)
        return voucher

    @router.post("/v1/admin/facility/vouchers/{code}/toggle", response_model=ParkingVoucher)
    async def admin_toggle_voucher(code: str, payload: VoucherToggleRequest) -> ParkingVoucher:
        voucher = _resolve_vouchers(state).toggle_voucher(code, active=payload.active)
        state.metrics.record_request("/v1/admin/facility/vouchers/toggle", 200, 0.1)
        return voucher

    @router.post("/v1/facility/vouchers/redeem", response_model=VoucherRedemptionRecord)
    async def redeem_facility_voucher(payload: VoucherRedeemRequest) -> VoucherRedemptionRecord:
        rec = _resolve_vouchers(state).redeem_voucher(
            code=payload.code,
            plate_text=payload.plate_text,
            base_amount=payload.base_amount,
            hourly_rate=payload.hourly_rate,
        )
        state.metrics.record_request("/v1/facility/vouchers/redeem", 200, 0.1)
        return rec

    @router.get("/v1/facility/emergency/status", response_model=EmergencyModeState)
    async def get_emergency_status(limit: int = 30) -> EmergencyModeState:
        result = _resolve_emergency(state).status(history_limit=limit)
        state.metrics.record_request("/v1/facility/emergency/status", 200, 0.1)
        return result

    @router.post("/v1/admin/facility/emergency/activate", response_model=EmergencyModeState)
    async def admin_activate_emergency(payload: EmergencyActivateRequest) -> EmergencyModeState:
        result = _resolve_emergency(state).activate(
            reason=payload.reason,
            triggered_by=payload.triggered_by,
            note=payload.note,
            banner_message=payload.banner_message,
        )
        state.gate_bridge.manual_pulse(
            line_1="ACIL TAHLIYE",
            line_2=f"{payload.reason.upper()} - BARIYER ACIK",
        )
        state.event_hub.publish(
            event_type="emergency_activated",
            summary=result.banner_message,
            severity="alert",
        )
        state.metrics.record_request("/v1/admin/facility/emergency/activate", 200, 0.1)
        return result

    @router.post("/v1/admin/facility/emergency/deactivate", response_model=EmergencyModeState)
    async def admin_deactivate_emergency(
        payload: EmergencyDeactivateRequest,
    ) -> EmergencyModeState:
        result = _resolve_emergency(state).deactivate(
            triggered_by=payload.triggered_by,
            note=payload.note,
        )
        state.event_hub.publish(
            event_type="emergency_deactivated",
            summary="Normal isletim moduna donuldu",
            severity="info",
        )
        state.metrics.record_request("/v1/admin/facility/emergency/deactivate", 200, 0.1)
        return result

    @router.get("/v1/facility/inspections/summary", response_model=InspectionsAndLostFoundSummary)
    async def get_inspections_summary(
        plate: str = "",
        limit: int = 50,
    ) -> InspectionsAndLostFoundSummary:
        result = _resolve_inspections(state).summary(plate_query=plate, limit=limit)
        state.metrics.record_request("/v1/facility/inspections/summary", 200, 0.1)
        return result

    @router.post("/v1/facility/inspections/vehicle", response_model=VehicleIntakeInspection)
    async def create_vehicle_inspection(
        payload: VehicleInspectionCreateRequest,
    ) -> VehicleIntakeInspection:
        rec = _resolve_inspections(state).record_inspection(
            plate_text=payload.plate_text,
            inspector=payload.inspector,
            damaged_zones=payload.damaged_zones,
            severity=payload.severity,
            notes=payload.notes,
        )
        state.metrics.record_request("/v1/facility/inspections/vehicle", 200, 0.1)
        return rec

    @router.post("/v1/facility/lost-found", response_model=LostFoundItem)
    async def report_lost_found_item(payload: LostFoundCreateRequest) -> LostFoundItem:
        item = _resolve_inspections(state).report_lost_item(
            title=payload.title,
            category=payload.category,
            location_found=payload.location_found,
            plate_text=payload.plate_text,
            notes=payload.notes,
        )
        state.metrics.record_request("/v1/facility/lost-found", 200, 0.1)
        return item

    @router.post("/v1/facility/lost-found/{item_id}/status", response_model=LostFoundItem)
    async def update_lost_found_status(
        item_id: str,
        payload: LostFoundStatusUpdateRequest,
    ) -> LostFoundItem:
        item = _resolve_inspections(state).update_lost_item_status(
            item_id,
            status=payload.status,
            claimed_by=payload.claimed_by,
            notes=payload.notes,
        )
        state.metrics.record_request("/v1/facility/lost-found/status", 200, 0.1)
        return item

    return router


__all__ = ["build_facility_router"]
