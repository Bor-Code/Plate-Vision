from fastapi import APIRouter

from plate_vision.serving.retrieval import (
    RetrievalBoardSummary,
    VehicleRetrievalManager,
    VehicleRetrievalRequestRecord,
)
from plate_vision.serving.schemas import (
    RetrievalCreateRequest,
    RetrievalUpdateRequest,
)
from plate_vision.serving.state import ServingState


def _resolve_retrieval(state: ServingState) -> VehicleRetrievalManager:
    if state.retrieval is None:
        state.retrieval = VehicleRetrievalManager(state.db_engine)
    return state.retrieval


def build_commerce_router(state: ServingState) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/commerce/retrieval", response_model=RetrievalBoardSummary)
    async def list_retrieval_requests(
        status: str | None = None,
        limit: int = 50,
    ) -> RetrievalBoardSummary:
        result = _resolve_retrieval(state).summary(status=status, limit=limit)
        state.metrics.record_request("/v1/commerce/retrieval", 200, 0.1)
        return result

    @router.post("/v1/commerce/retrieval", response_model=VehicleRetrievalRequestRecord)
    async def create_retrieval_request(
        payload: RetrievalCreateRequest,
    ) -> VehicleRetrievalRequestRecord:
        rec = _resolve_retrieval(state).create_request(
            plate_text=payload.plate_text,
            ticket_code=payload.ticket_code,
            pickup_gate=payload.pickup_gate,
            eta_minutes=payload.eta_minutes,
        )
        state.metrics.record_request("/v1/commerce/retrieval", 200, 0.1)
        return rec

    @router.post(
        "/v1/commerce/retrieval/{request_id}/status",
        response_model=VehicleRetrievalRequestRecord,
    )
    async def update_retrieval_request_status(
        request_id: str,
        payload: RetrievalUpdateRequest,
    ) -> VehicleRetrievalRequestRecord:
        rec = _resolve_retrieval(state).update_request(
            request_id,
            status=payload.status,
            valet_runner=payload.valet_runner,
            eta_minutes=payload.eta_minutes,
        )
        state.metrics.record_request("/v1/commerce/retrieval/status", 200, 0.1)
        return rec

    return router


__all__ = ["build_commerce_router"]
