from fastapi import APIRouter

from plate_vision.serving.deliveries import (
    DeliveryBoardSummary,
    DeliveryFastPass,
    DeliveryFastPassManager,
)
from plate_vision.serving.schemas import DeliveryPassCreateRequest
from plate_vision.serving.state import ServingState


def _resolve_deliveries(state: ServingState) -> DeliveryFastPassManager:
    if state.deliveries is None:
        state.deliveries = DeliveryFastPassManager(state.db_engine)
    return state.deliveries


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

    return router


__all__ = ["build_campus_router"]
