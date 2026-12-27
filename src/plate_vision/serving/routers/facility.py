from fastapi import APIRouter

from plate_vision.serving.schemas import (
    SlotAssignRequest,
    SlotSearchResponse,
    SlotStatusUpdateRequest,
)
from plate_vision.serving.slot_map import ParkingSlot, ParkingSlotMapManager, SlotMapSummary
from plate_vision.serving.state import ServingState


def _resolve_slot_map(state: ServingState) -> ParkingSlotMapManager:
    if state.slot_map is None:
        state.slot_map = ParkingSlotMapManager(state.db_engine)
    return state.slot_map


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

    return router


__all__ = ["build_facility_router"]
