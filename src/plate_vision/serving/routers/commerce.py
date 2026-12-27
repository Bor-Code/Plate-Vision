from fastapi import APIRouter

from plate_vision.serving.corporate import (
    CorporateAccount,
    CorporateAccountManager,
    CorporateBillingSummary,
    CorporateInvoice,
)
from plate_vision.serving.retrieval import (
    RetrievalBoardSummary,
    VehicleRetrievalManager,
    VehicleRetrievalRequestRecord,
)
from plate_vision.serving.schemas import (
    CorporateAccountCreateRequest,
    CorporateInvoiceCreateRequest,
    CorporateInvoiceStatusRequest,
    CorporatePlateAddRequest,
    RetrievalCreateRequest,
    RetrievalUpdateRequest,
)
from plate_vision.serving.state import ServingState


def _resolve_retrieval(state: ServingState) -> VehicleRetrievalManager:
    if state.retrieval is None:
        state.retrieval = VehicleRetrievalManager(state.db_engine)
    return state.retrieval


def _resolve_corporate(state: ServingState) -> CorporateAccountManager:
    if state.corporate is None:
        state.corporate = CorporateAccountManager(state.db_engine)
    return state.corporate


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

    @router.get("/v1/commerce/corporate", response_model=CorporateBillingSummary)
    async def get_corporate_billing_summary(limit: int = 50) -> CorporateBillingSummary:
        result = _resolve_corporate(state).summary(limit=limit)
        state.metrics.record_request("/v1/commerce/corporate", 200, 0.1)
        return result

    @router.post("/v1/admin/commerce/corporate/accounts", response_model=CorporateAccount)
    async def admin_create_corporate_account(
        payload: CorporateAccountCreateRequest,
    ) -> CorporateAccount:
        acct = _resolve_corporate(state).create_account(
            company_name=payload.company_name,
            tax_id=payload.tax_id,
            vehicle_quota=payload.vehicle_quota,
            monthly_rate_per_vehicle=payload.monthly_rate_per_vehicle,
        )
        state.metrics.record_request("/v1/admin/commerce/corporate/accounts", 200, 0.1)
        return acct

    @router.post(
        "/v1/admin/commerce/corporate/accounts/{account_id}/plates",
        response_model=CorporateAccount,
    )
    async def admin_add_corporate_plate(
        account_id: str,
        payload: CorporatePlateAddRequest,
    ) -> CorporateAccount:
        acct = _resolve_corporate(state).add_plate(account_id, payload.plate_text)
        state.metrics.record_request("/v1/admin/commerce/corporate/accounts/plates", 200, 0.1)
        return acct

    @router.post("/v1/admin/commerce/corporate/invoices", response_model=CorporateInvoice)
    async def admin_create_corporate_invoice(
        payload: CorporateInvoiceCreateRequest,
    ) -> CorporateInvoice:
        inv = _resolve_corporate(state).generate_invoice(
            payload.account_id,
            payload.billing_period,
        )
        state.metrics.record_request("/v1/admin/commerce/corporate/invoices", 200, 0.1)
        return inv

    @router.post(
        "/v1/admin/commerce/corporate/invoices/{invoice_id}/status",
        response_model=CorporateInvoice,
    )
    async def admin_update_corporate_invoice_status(
        invoice_id: str,
        payload: CorporateInvoiceStatusRequest,
    ) -> CorporateInvoice:
        inv = _resolve_corporate(state).update_invoice_status(invoice_id, payload.status)
        state.metrics.record_request("/v1/admin/commerce/corporate/invoices/status", 200, 0.1)
        return inv

    return router


__all__ = ["build_commerce_router"]
