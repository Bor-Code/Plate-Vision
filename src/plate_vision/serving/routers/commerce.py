from fastapi import APIRouter

from plate_vision.serving.assets import (
    AssetMaintenanceManager,
    AssetMaintenanceSummary,
    AssetMaintenanceTicket,
)
from plate_vision.serving.clearance import (
    ClearanceCheckRecord,
    ClearancePolicyConfig,
    ClearanceSummary,
    VehicleClearanceGuard,
)
from plate_vision.serving.corporate import (
    CorporateAccount,
    CorporateAccountManager,
    CorporateBillingSummary,
    CorporateInvoice,
)
from plate_vision.serving.pos_ledger import (
    CashReconciliationReport,
    PosLedgerManager,
    PosLedgerSummary,
    PosPaymentEntry,
)
from plate_vision.serving.retrieval import (
    RetrievalBoardSummary,
    VehicleRetrievalManager,
    VehicleRetrievalRequestRecord,
)
from plate_vision.serving.schemas import (
    AssetTicketCreateRequest,
    AssetTicketUpdateRequest,
    CashReconcileRequest,
    ClearanceEvaluateRequest,
    ClearancePolicyUpdateRequest,
    CorporateAccountCreateRequest,
    CorporateInvoiceCreateRequest,
    CorporateInvoiceStatusRequest,
    CorporatePlateAddRequest,
    PosPaymentCreateRequest,
    RetrievalCreateRequest,
    RetrievalUpdateRequest,
    SurgeQuoteRequest,
    SurgeRuleCreateRequest,
    SurgeRuleToggleRequest,
)
from plate_vision.serving.state import ServingState
from plate_vision.serving.surge_pricing import (
    DynamicSurgePricingEngine,
    SurgePricingRule,
    SurgePricingSummary,
    SurgeQuoteResult,
)


def _resolve_retrieval(state: ServingState) -> VehicleRetrievalManager:
    if state.retrieval is None:
        state.retrieval = VehicleRetrievalManager(state.db_engine)
    return state.retrieval


def _resolve_corporate(state: ServingState) -> CorporateAccountManager:
    if state.corporate is None:
        state.corporate = CorporateAccountManager(state.db_engine)
    return state.corporate


def _resolve_clearance(state: ServingState) -> VehicleClearanceGuard:
    if state.clearance is None:
        state.clearance = VehicleClearanceGuard(state.db_engine)
    return state.clearance


def _resolve_surge(state: ServingState) -> DynamicSurgePricingEngine:
    if state.surge_pricing is None:
        state.surge_pricing = DynamicSurgePricingEngine(state.db_engine)
    return state.surge_pricing


def _resolve_pos_ledger(state: ServingState) -> PosLedgerManager:
    if state.pos_ledger is None:
        state.pos_ledger = PosLedgerManager(state.db_engine)
    return state.pos_ledger


def _resolve_assets(state: ServingState) -> AssetMaintenanceManager:
    if state.assets is None:
        state.assets = AssetMaintenanceManager(state.db_engine)
    return state.assets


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

    @router.get("/v1/commerce/clearance/summary", response_model=ClearanceSummary)
    async def get_clearance_summary(limit: int = 40) -> ClearanceSummary:
        result = _resolve_clearance(state).summary(limit=limit)
        state.metrics.record_request("/v1/commerce/clearance/summary", 200, 0.1)
        return result

    @router.post("/v1/commerce/clearance/evaluate", response_model=ClearanceCheckRecord)
    async def evaluate_vehicle_clearance(
        payload: ClearanceEvaluateRequest,
    ) -> ClearanceCheckRecord:
        rec = _resolve_clearance(state).evaluate_entry(
            plate_text=payload.plate_text,
            vehicle_class=payload.vehicle_class,
            height_cm=payload.height_cm,
            has_lpg=payload.has_lpg,
        )
        state.metrics.record_request("/v1/commerce/clearance/evaluate", 200, 0.1)
        return rec

    @router.post("/v1/admin/commerce/clearance/policy", response_model=ClearancePolicyConfig)
    async def admin_update_clearance_policy(
        payload: ClearancePolicyUpdateRequest,
    ) -> ClearancePolicyConfig:
        cfg = _resolve_clearance(state).update_policy(
            max_height_cm=payload.max_height_cm,
            block_lpg_indoor=payload.block_lpg_indoor,
            block_trucks_indoor=payload.block_trucks_indoor,
            outdoor_zone_label=payload.outdoor_zone_label,
        )
        state.metrics.record_request("/v1/admin/commerce/clearance/policy", 200, 0.1)
        return cfg

    @router.get("/v1/commerce/pricing/surge", response_model=SurgePricingSummary)
    async def get_surge_pricing_summary() -> SurgePricingSummary:
        result = _resolve_surge(state).summary()
        state.metrics.record_request("/v1/commerce/pricing/surge", 200, 0.1)
        return result

    @router.post("/v1/commerce/pricing/quote", response_model=SurgeQuoteResult)
    async def quote_surge_price(payload: SurgeQuoteRequest) -> SurgeQuoteResult:
        res = _resolve_surge(state).quote_price(
            base_hourly_rate=payload.base_hourly_rate,
            hours=payload.hours,
            occupancy_pct=payload.occupancy_pct,
            event_tag=payload.event_tag,
        )
        state.metrics.record_request("/v1/commerce/pricing/quote", 200, 0.1)
        return res

    @router.post("/v1/admin/commerce/pricing/rules", response_model=SurgePricingRule)
    async def admin_create_surge_rule(payload: SurgeRuleCreateRequest) -> SurgePricingRule:
        rule = _resolve_surge(state).create_rule(
            name=payload.name,
            min_occupancy_pct=payload.min_occupancy_pct,
            multiplier=payload.multiplier,
            event_tag=payload.event_tag,
        )
        state.metrics.record_request("/v1/admin/commerce/pricing/rules", 200, 0.1)
        return rule

    @router.post(
        "/v1/admin/commerce/pricing/rules/{rule_id}/toggle",
        response_model=SurgePricingRule,
    )
    async def admin_toggle_surge_rule(
        rule_id: str,
        payload: SurgeRuleToggleRequest,
    ) -> SurgePricingRule:
        rule = _resolve_surge(state).toggle_rule(rule_id, active=payload.active)
        state.metrics.record_request("/v1/admin/commerce/pricing/rules/toggle", 200, 0.1)
        return rule

    @router.get("/v1/commerce/pos/summary", response_model=PosLedgerSummary)
    async def get_pos_ledger_summary(limit: int = 50) -> PosLedgerSummary:
        result = _resolve_pos_ledger(state).summary(limit=limit)
        state.metrics.record_request("/v1/commerce/pos/summary", 200, 0.1)
        return result

    @router.post("/v1/commerce/pos/payments", response_model=PosPaymentEntry)
    async def record_pos_payment(payload: PosPaymentCreateRequest) -> PosPaymentEntry:
        entry = _resolve_pos_ledger(state).record_payment(
            plate_text=payload.plate_text,
            amount=payload.amount,
            method=payload.method,
            category=payload.category,
            operator_name=payload.operator_name,
            reference=payload.reference,
        )
        state.metrics.record_request("/v1/commerce/pos/payments", 200, 0.1)
        return entry

    @router.post("/v1/commerce/pos/reconcile", response_model=CashReconciliationReport)
    async def reconcile_pos_cash(payload: CashReconcileRequest) -> CashReconciliationReport:
        report = _resolve_pos_ledger(state).reconcile_cash(
            operator_name=payload.operator_name,
            counted_cash=payload.counted_cash,
            note=payload.note,
        )
        state.metrics.record_request("/v1/commerce/pos/reconcile", 200, 0.1)
        return report

    @router.get("/v1/commerce/assets/tickets", response_model=AssetMaintenanceSummary)
    async def list_asset_maintenance_tickets(
        status: str | None = None,
        limit: int = 50,
    ) -> AssetMaintenanceSummary:
        result = _resolve_assets(state).summary(status=status, limit=limit)
        state.metrics.record_request("/v1/commerce/assets/tickets", 200, 0.1)
        return result

    @router.post("/v1/commerce/assets/tickets", response_model=AssetMaintenanceTicket)
    async def create_asset_maintenance_ticket(
        payload: AssetTicketCreateRequest,
    ) -> AssetMaintenanceTicket:
        ticket = _resolve_assets(state).create_ticket(
            asset_code=payload.asset_code,
            asset_type=payload.asset_type,
            title=payload.title,
            priority=payload.priority,
            next_pm_date=payload.next_pm_date,
        )
        state.metrics.record_request("/v1/commerce/assets/tickets", 200, 0.1)
        return ticket

    @router.post(
        "/v1/commerce/assets/tickets/{ticket_id}/status",
        response_model=AssetMaintenanceTicket,
    )
    async def update_asset_maintenance_ticket(
        ticket_id: str,
        payload: AssetTicketUpdateRequest,
    ) -> AssetMaintenanceTicket:
        ticket = _resolve_assets(state).update_ticket(
            ticket_id,
            status=payload.status,
            technician=payload.technician,
            next_pm_date=payload.next_pm_date,
        )
        state.metrics.record_request("/v1/commerce/assets/tickets/status", 200, 0.1)
        return ticket

    return router


__all__ = ["build_commerce_router"]
