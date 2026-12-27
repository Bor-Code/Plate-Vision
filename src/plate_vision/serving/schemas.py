from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.data.active_learning import (
    HardExampleCandidate,
    LabeledReviewRecord,
    ReviewDecisionStatus,
)
from plate_vision.db import (
    BackgroundJobRecord,
    DatabaseHealthStatus,
    JobQueueStats,
    MigrationStatusReport,
    PageMeta,
    ParkingSite,
    TenantWatchlistEntry,
)
from plate_vision.evaluation.shadow import ShadowComparisonRecord
from plate_vision.pipeline.cloud_api_backend import (
    CloudApiProvider,
    CloudApiStats,
    CloudApiTestResult,
)
from plate_vision.pipeline.privacy import RedactionMode
from plate_vision.pipeline.quality import QualityThresholds
from plate_vision.pipeline.runner import PipelineInferenceResult, PlatePredictionResult
from plate_vision.pipeline.watchlist import WatchlistCategory, WatchlistEntry, WatchlistMatch
from plate_vision.plugins.favorites import FavoritePlateShortcut
from plate_vision.plugins.gate_rules import (
    CustomGateRule,
    CustomGateRuleMatch,
    GateRuleActionType,
    GateRuleConditionType,
)
from plate_vision.plugins.maintenance import MaintenanceRunReport
from plate_vision.plugins.operator_tools import (
    NotePriority,
    OperatorNote,
    OperatorPluginInfo,
)
from plate_vision.plugins.registry import (
    PluginEventType,
    PluginExecutionLog,
    PluginMetadata,
)
from plate_vision.serving.abandoned import AbandonedStage
from plate_vision.serving.accessibility import AssistanceNeed, AssistanceStatus
from plate_vision.serving.alert_rules import AnomalyAlert, AnomalyRule, AnomalyRuleType
from plate_vision.serving.assets import AssetType, MaintenanceTicketStatus, TicketPriority
from plate_vision.serving.bay_sharing import BaySlotRole
from plate_vision.serving.car_wash import WashOrderStatus, WashPackageCode
from plate_vision.serving.clearance import VehicleClass
from plate_vision.serving.corporate import InvoiceStatus
from plate_vision.serving.deliveries import DeliveryType
from plate_vision.serving.disputes import DisputeReason
from plate_vision.serving.emergency import EmergencyReason
from plate_vision.serving.environment import VentilationMode
from plate_vision.serving.ev_charging import ChargerStatus
from plate_vision.serving.events import RealtimeEvent
from plate_vision.serving.gate_bridge import (
    GateBridgeConfig,
    GateRelayDispatchRecord,
    LedDisplayState,
)
from plate_vision.serving.incidents import (
    IncidentSeverity,
    SecurityIncidentReport,
)
from plate_vision.serving.inspections import DamageSeverity, LostFoundStatus
from plate_vision.serving.notifications import (
    NotificationConfigPublic,
    NotificationDeliveryRecord,
)
from plate_vision.serving.pos_ledger import PaymentMethod
from plate_vision.serving.retrieval import RetrievalStatus
from plate_vision.serving.shifts import OperatorShiftRecord
from plate_vision.serving.slot_map import ParkingSlot, SlotStatus
from plate_vision.serving.tickets import ParkingTicketRecord
from plate_vision.serving.vouchers import VoucherDiscountType
from plate_vision.serving.webhooks import AlertEventType, WebhookDeliveryRecord
from plate_vision.utils.storage import PredictionAuditRecord
from plate_vision.video.analytics import TrafficAnalyticsReport
from plate_vision.video.cameras import (
    CameraDispatchResult,
    CameraGateDirection,
    CameraStreamConfig,
)
from plate_vision.video.enforcement import SignalPhase, TrafficViolationTicket, ViolationType
from plate_vision.video.fleet import TerminalZoneType
from plate_vision.video.parking import (
    GateAccessDecision,
    ParkingSession,
    ParkingSubscription,
    ParkingZone,
    VisitorPass,
)
from plate_vision.video.processor import VideoStreamSummary
from plate_vision.video.reservations import ParkingReservation
from plate_vision.video.toll import TollAccount, VehicleTollClass
from plate_vision.video.valet import ValetTicket


class SinglePredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    image_base64: str = Field(min_length=1)
    mime_type: str = Field(default="image/png", min_length=1)
    country_code: str | None = Field(default=None)


class AnnotatedPredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    image_base64: str = Field(min_length=1)
    mime_type: str = Field(default="image/png", min_length=1)
    country_code: str | None = Field(default=None)
    line_thickness: int = Field(default=2, ge=1, le=12)
    draw_label: bool = Field(default=True)


class AnnotatedPredictResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    annotated_image_base64: str
    mime_type: str
    plates: tuple[PlatePredictionResult, ...]
    latency_ms: float = Field(ge=0.0)


class ImageQualityAssessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    image_base64: str = Field(min_length=1)
    mime_type: str = Field(default="image/png", min_length=1)
    thresholds: QualityThresholds | None = Field(default=None)


class BatchPredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    items: tuple[SinglePredictRequest, ...] = Field(min_length=1)


class VideoPredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    frames: tuple[SinglePredictRequest, ...] = Field(min_length=1)
    fps: float = Field(default=30.0, gt=0.0)


class VideoAnalyticsPredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    frames: tuple[SinglePredictRequest, ...] = Field(min_length=1)
    fps: float = Field(default=30.0, gt=0.0)
    pixels_per_meter: float = Field(default=25.0, gt=0.0)
    speed_limit_kmh: float = Field(default=90.0, gt=0.0)


class VideoAnalyticsPredictResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    stream_summary: VideoStreamSummary
    analytics: TrafficAnalyticsReport


class BatchPredictResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    results: tuple[PipelineInferenceResult, ...]
    total_plates: int = Field(ge=0)
    batch_latency_ms: float = Field(ge=0.0)


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    records: tuple[PredictionAuditRecord, ...]
    count: int = Field(ge=0)


class AuditPruneResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    deleted_count: int = Field(ge=0)
    remaining_count: int = Field(ge=0)
    cutoff_epoch_ms: int = Field(ge=0)


class CacheStatsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    enabled: bool
    size: int = Field(ge=0)
    max_entries: int = Field(ge=0)
    hits: int = Field(ge=0)
    misses: int = Field(ge=0)
    hit_rate: float = Field(ge=0.0, le=1.0)


class CacheClearResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    cleared_entries: int = Field(ge=0)
    cache_enabled: bool


class WatchlistCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    country_code: str = Field(default="TR", min_length=2)


class WatchlistCheckResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    matches: tuple[WatchlistMatch, ...]
    matched: bool


class WatchlistEntryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2)
    country_code: str = Field(default="TR", min_length=2)
    category: WatchlistCategory
    note: str = Field(default="")


class WatchlistEntriesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    entries: tuple[WatchlistEntry, ...]
    count: int = Field(ge=0)


class WatchlistRemoveResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    removed: bool
    remaining_count: int = Field(ge=0)


class WatchlistBulkCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    entries: tuple[WatchlistEntryCreateRequest, ...] = Field(min_length=1)


class CountryProfilesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    country_codes: tuple[str, ...]
    count: int = Field(ge=0)


class PlateFormatValidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    country_code: str = Field(default="TR", min_length=2)


class PlateFormatValidateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    country_code: str
    raw_text: str
    normalized_text: str
    corrected_text: str
    is_valid_format: bool
    was_corrected: bool


class CountryAutoDetectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    candidate_countries: tuple[str, ...] | None = Field(default=None)


class ServiceInfoResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    service: str
    version: str
    inference_backend: str
    detector_model: str
    ocr_model: str
    audit_storage_backend: str
    watchlist_persistent: bool
    webhook_configured: bool
    registered_countries_count: int = Field(ge=0)


class PrivacyRedactRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    image_base64: str = Field(min_length=1)
    mime_type: str = Field(default="image/png", min_length=1)
    country_code: str | None = Field(default=None)
    mode: RedactionMode = Field(default=RedactionMode.BLUR)
    block_size: int = Field(default=8, ge=2, le=32)
    fill_value: int = Field(default=0, ge=0, le=255)


class PrivacyRedactResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    redacted_image_base64: str
    mime_type: str
    redacted_count: int = Field(ge=0)
    mode: RedactionMode
    plates: tuple[PlatePredictionResult, ...]
    latency_ms: float = Field(ge=0.0)


class DriftEvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    brightness: tuple[float, ...] = Field(min_length=1)
    contrast: tuple[float, ...] = Field(min_length=1)
    confidences: tuple[float, ...] = Field(min_length=1)


class HealthStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: str
    service: str
    version: str


class ReadinessStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ready: bool
    detector_loaded: bool
    recognizer_loaded: bool


class StructuredErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    error_code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ParkingGateEventRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    country_code: str = Field(default="TR", min_length=2)
    timestamp_ms: int = Field(ge=0)
    zone_id: str | None = None


class ParkingStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    occupancy_count: int = Field(ge=0)
    capacity: int = Field(ge=1)
    total_revenue: float = Field(ge=0.0)
    active_sessions: tuple[ParkingSession, ...]
    closed_sessions: tuple[ParkingSession, ...]


class ParkingTariffUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    grace_period_minutes: float = Field(default=15.0, ge=0.0)
    hourly_rate: float = Field(default=50.0, ge=0.0)
    daily_max_rate: float = Field(default=400.0, ge=0.0)
    vip_free_parking: bool = Field(default=True)
    currency: str = Field(default="TRY", min_length=3, max_length=3)


class ParkingSubscriptionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2)
    country_code: str = Field(default="TR", min_length=2)
    holder_name: str = ""
    plan_name: str = "monthly"
    valid_until_epoch_ms: int = Field(ge=0)
    free_parking: bool = True


class ParkingSubscriptionsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    subscriptions: tuple[ParkingSubscription, ...]
    count: int = Field(ge=0)


class ParkingSubscriptionRemoveResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str
    country_code: str
    removed: bool


class ParkingZoneUpsertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    zone_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    capacity: int = Field(ge=1)


class ParkingZonesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    zones: tuple[ParkingZone, ...]
    count: int = Field(ge=0)


class VisitorPassCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2)
    country_code: str = Field(default="TR", min_length=2)
    guest_name: str = ""
    zone_id: str = "MAIN"
    valid_until_epoch_ms: int = Field(ge=0)
    free_minutes: float = Field(default=120.0, ge=0.0)


class VisitorPassesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    visitors: tuple[VisitorPass, ...]
    count: int = Field(ge=0)


class VisitorPassRemoveResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str
    country_code: str
    removed: bool


class CorridorCheckpointEventRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    country_code: str = Field(default="TR", min_length=2)
    checkpoint_id: str = Field(default="CP_01", min_length=1)
    timestamp_ms: int = Field(ge=0)


class LezInspectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    country_code: str = Field(default="TR", min_length=2)
    day_of_month: int = Field(default=1, ge=1, le=31)


class JourneyQueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    country_code: str = Field(default="TR", min_length=2)


class CameraTamperCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    camera_id: str = Field(min_length=1)
    image_base64: str = Field(min_length=1)
    mime_type: str = Field(default="image/png", min_length=1)
    calibrate_reference: bool = False


class CameraTamperAlertsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    alerted_cameras: tuple[str, ...]
    count: int = Field(ge=0)


class FleetCheckInRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    country_code: str = Field(default="TR", min_length=2)
    carrier_name: str = Field(default="DEFAULT_CARRIER", min_length=1)
    assigned_zone: TerminalZoneType = TerminalZoneType.LOADING_DOCK
    timestamp_ms: int = Field(ge=0)


class FleetCheckOutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    country_code: str = Field(default="TR", min_length=2)
    timestamp_ms: int = Field(ge=0)


class TollAccountRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    country_code: str = Field(default="TR", min_length=2)
    vehicle_class: VehicleTollClass = VehicleTollClass.PASSENGER
    balance: float = Field(default=0.0, ge=0.0)
    postpaid_enabled: bool = False
    is_exempt: bool = False


class TollTopUpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    country_code: str = Field(default="TR", min_length=2)
    amount: float = Field(gt=0.0)


class TollPassageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    country_code: str = Field(default="TR", min_length=2)
    timestamp_ms: int = Field(ge=0)
    vehicle_class: VehicleTollClass | None = None


class EnforcementRuleRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    zone_id: str = Field(min_length=1)
    violation_type: ViolationType
    fine_amount: float = Field(ge=0.0)
    currency: str = Field(default="TRY", min_length=3, max_length=3)
    red_light_grace_ms: int = Field(default=500, ge=0)
    cooldown_seconds: float = Field(default=60.0, ge=0.0)
    min_confidence: float = Field(default=0.75, ge=0.0, le=1.0)


class EnforcementExemptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=1)
    country_code: str = Field(default="TR", min_length=2)
    zone_id: str | None = None


class EnforcementExemptResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2)
    country_code: str = Field(min_length=2)
    zone_id: str | None = None


class EnforcementEvaluateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    zone_id: str = Field(min_length=1)
    plate_text: str = Field(min_length=2)
    country_code: str = Field(default="TR", min_length=2)
    timestamp_ms: int = Field(ge=0)
    confidence: float = Field(ge=0.0, le=1.0)
    frame_indices: tuple[int, ...] = (0,)
    signal_phase: SignalPhase | None = None
    signal_elapsed_ms: int = Field(default=0, ge=0)
    speed_kmh: float | None = Field(default=None, ge=0.0)


class EnforcementEvaluateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    issued: bool
    ticket: TrafficViolationTicket | None = None


class EnforcementTicketsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tickets: tuple[TrafficViolationTicket, ...]
    count: int = Field(ge=0)


class WebhookDeliveriesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    deliveries: tuple[WebhookDeliveryRecord, ...]
    count: int = Field(ge=0)
    total_dispatched: int = Field(ge=0)
    delivered_count: int = Field(ge=0)
    dead_letter_count: int = Field(ge=0)


class WebhookTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(default="34TEST01", min_length=1)
    country_code: str = Field(default="TR", min_length=2)
    event_type: AlertEventType = Field(default=AlertEventType.WATCHLIST_HIT)
    note: str = Field(default="manual_test")


class ActiveLearningQueueResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    candidates: tuple[HardExampleCandidate, ...]
    count: int = Field(ge=0)
    total_enqueued: int = Field(ge=0)


class ActiveLearningExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    output_path: str = Field(min_length=1)
    limit: int | None = Field(default=None, ge=1)


class ActiveLearningExportResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    output_path: str
    exported_count: int = Field(ge=0)


class ActiveLearningClearResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    cleared_count: int = Field(ge=0)


class ActiveLearningReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sample_id: str = Field(min_length=1)
    status: ReviewDecisionStatus
    corrected_plate_text: str | None = None
    country_code: str | None = None
    reviewer_note: str = ""


class ActiveLearningReviewedResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    records: tuple[LabeledReviewRecord, ...]
    count: int = Field(ge=0)


class ActiveLearningReviewedExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    output_path: str = Field(min_length=1)
    limit: int | None = Field(default=None, ge=1)


class ShadowRecordsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    records: tuple[ShadowComparisonRecord, ...]
    count: int = Field(ge=0)


class ShadowClearResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    cleared_count: int = Field(ge=0)


class WebhookReplayResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    replayed_count: int = Field(ge=0)
    succeeded_count: int = Field(ge=0)
    remaining_dead_letters: int = Field(ge=0)
    deliveries: tuple[WebhookDeliveryRecord, ...]


class AuthLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class AuthUserResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    username: str
    role: str
    display_name: str
    permissions: tuple[str, ...]


class AuthLoginResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    token: str
    user: AuthUserResponse


class AuthLogoutResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    logged_out: bool


class AuthUserSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    username: str
    role: str
    display_name: str
    is_active: bool
    created_at_ms: int


class AuthUsersListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    users: tuple[AuthUserSummary, ...]
    count: int = Field(ge=0)


class AuthUserCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    username: str = Field(min_length=2)
    password: str = Field(min_length=4)
    role: Literal["admin", "operator"] = "operator"
    display_name: str = ""


class AuthUserStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    is_active: bool


class AuthPasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    new_password: str = Field(min_length=4)


class AuthSelfPasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=4, max_length=128)


class AuthUserDeleteResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    username: str
    deleted: bool


class AuthAuditLogItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    timestamp_epoch_ms: int
    username: str
    event_type: str
    success: bool
    detail: str


class AuthAuditLogsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    events: tuple[AuthAuditLogItem, ...]
    count: int


class AuthUserUnlockResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    username: str
    unlocked: bool


class CameraRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    camera_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    stream_url: str = Field(min_length=4)
    gate_direction: CameraGateDirection = "entry"
    auto_barrier: bool = True
    enabled: bool = True
    country_code: str = Field(default="TR", min_length=2)


class CameraListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    cameras: tuple[CameraStreamConfig, ...]
    count: int = Field(ge=0)


class CameraRemoveResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    camera_id: str
    removed: bool


class CameraTriggerPlateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2)
    country_code: str | None = None
    timestamp_ms: int = Field(ge=0)


class CameraFrameScanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    image_base64: str = Field(min_length=1)
    mime_type: str = Field(default="image/png", min_length=1)
    timestamp_ms: int = Field(ge=0)


class CameraFrameScanResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    camera_id: str
    plates: tuple[PlatePredictionResult, ...]
    dispatch: CameraDispatchResult | None = None
    latency_ms: float = Field(ge=0.0)


class CameraHistoryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    events: tuple[CameraDispatchResult, ...]
    count: int = Field(ge=0)


class RealtimeEventsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    events: tuple[RealtimeEvent, ...]
    count: int = Field(ge=0)
    last_event_id: int = Field(ge=0)


class VehicleProfileResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str
    country_code: str
    watchlist_matches: tuple[WatchlistMatch, ...]
    active_parking: ParkingSession | None = None
    closed_parking_count: int = Field(ge=0)
    total_parking_spent: float = Field(ge=0.0)
    subscription: ParkingSubscription | None = None
    visitor_pass: VisitorPass | None = None
    toll_account: TollAccount | None = None
    enforcement_tickets: tuple[TrafficViolationTicket, ...]
    journey_sightings_count: int = Field(ge=0)
    visited_camera_ids: tuple[str, ...]
    recent_audit: tuple[PredictionAuditRecord, ...]


class ShiftOpenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    operator_username: str = Field(min_length=1)
    opening_cash: float = Field(default=0.0, ge=0.0)
    note: str = ""
    timestamp_ms: int | None = Field(default=None, ge=0)


class ShiftCloseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    closing_note: str = ""
    timestamp_ms: int | None = Field(default=None, ge=0)


class ShiftsListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    shifts: tuple[OperatorShiftRecord, ...]
    count: int = Field(ge=0)


class AnomalyRuleCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str = Field(min_length=1)
    rule_type: AnomalyRuleType
    enabled: bool = True
    threshold_minutes: float = Field(default=1440.0, gt=0.0)
    start_hour_utc: int = Field(default=0, ge=0, le=23)
    end_hour_utc: int = Field(default=6, ge=0, le=23)
    window_minutes: float = Field(default=60.0, gt=0.0)
    max_events_in_window: int = Field(default=3, ge=2)
    description: str = ""


class AnomalyRulesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rules: tuple[AnomalyRule, ...]
    count: int = Field(ge=0)


class AnomalyRuleRemoveResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str
    removed: bool


class AnomalyEvaluateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    now_epoch_ms: int | None = Field(default=None, ge=0)


class AnomalyEvaluateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    alerts: tuple[AnomalyAlert, ...]
    count: int = Field(ge=0)


class GateHardwareConfigRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    relay_url: str | None = None
    dry_run: bool = True
    pulse_duration_ms: int = Field(default=1500, ge=100, le=30000)
    timeout_seconds: float = Field(default=3.0, gt=0.0, le=30.0)


class GateHardwarePulseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    line_1: str = "MANUEL ACILIS"
    line_2: str = "IYI YOLCULUKLAR"


class GateHardwareStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    config: GateBridgeConfig
    led: LedDisplayState
    history: tuple[GateRelayDispatchRecord, ...]
    history_count: int = Field(ge=0)


class PluginListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plugins: tuple[PluginMetadata, ...]
    count: int = Field(ge=0)


class PluginToggleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    enabled: bool


class PluginConfigUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    config: dict[str, Any] = Field(default_factory=dict)


class PluginLogsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    logs: tuple[PluginExecutionLog, ...]
    count: int = Field(ge=0)


class PluginTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    message: str = Field(
        default="Test notification from Plate-Vision",
        min_length=1,
        max_length=500,
    )


class ExecutiveReportResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    generated_epoch_ms: int = Field(ge=0)
    occupancy_count: int = Field(ge=0)
    capacity: int = Field(ge=1)
    occupancy_percent: float = Field(ge=0.0)
    total_revenue: float = Field(ge=0.0)
    currency: str
    audit_records_count: int = Field(ge=0)
    unique_plates_count: int = Field(ge=0)
    watchlist_entries_count: int = Field(ge=0)
    subscriptions_count: int = Field(ge=0)
    shifts_count: int = Field(ge=0)
    shifts_collected_revenue: float = Field(ge=0.0)
    enabled_plugins_count: int = Field(ge=0)
    total_plugins_count: int = Field(ge=0)
    loyalty_auto_vip_count: int = Field(ge=0)
    anomaly_rules_count: int = Field(ge=0)


class OperatorPluginsListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plugins: tuple[OperatorPluginInfo, ...]
    count: int = Field(ge=0)


class OperatorShiftPerformanceItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    operator_username: str
    shifts_count: int = Field(ge=0)
    open_shifts_count: int = Field(ge=0)
    closed_shifts_count: int = Field(ge=0)
    entries_count: int = Field(ge=0)
    exits_count: int = Field(ge=0)
    total_collected_revenue: float = Field(ge=0.0)
    avg_shift_revenue: float = Field(ge=0.0)
    currency: str = "TRY"


class ShiftPerformanceResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    operators: tuple[OperatorShiftPerformanceItem, ...]
    total_shifts: int = Field(ge=0)
    total_collected_revenue: float = Field(ge=0.0)
    active_parking_count: int = Field(ge=0)
    total_parking_revenue: float = Field(ge=0.0)
    currency: str = "TRY"


class OperatorPluginRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(default="", max_length=32)
    country_code: str = Field(default="TR", min_length=2, max_length=4)
    duration_minutes: float = Field(default=60.0, ge=0.0, le=100_000.0)


class OperatorNoteCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    author: str = Field(default="operator", min_length=1, max_length=64)
    plate_text: str = Field(default="", max_length=32)
    priority: NotePriority = "normal"
    content: str = Field(min_length=1, max_length=500)


class OperatorNotesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    notes: tuple[OperatorNote, ...]
    count: int = Field(ge=0)


class OperatorNoteRemoveResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    note_id: str
    removed: bool


class ParkingTicketsListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tickets: tuple[ParkingTicketRecord, ...]
    count: int = Field(ge=0)


class ParkingTicketDetailResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ticket: ParkingTicketRecord
    qr_svg: str


class TicketCheckoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    timestamp_ms: int | None = Field(default=None, ge=0)


class TicketCheckoutResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ticket: ParkingTicketRecord
    decision: GateAccessDecision
    qr_svg: str


class ReservationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    country_code: str = Field(default="TR", min_length=2, max_length=4)
    slot_code: str = Field(default="A-01", min_length=1, max_length=16)
    zone_id: str = Field(default="MAIN", min_length=1, max_length=16)
    holder_name: str = Field(default="", max_length=80)
    start_epoch_ms: int | None = Field(default=None, ge=0)
    end_epoch_ms: int | None = Field(default=None, ge=0)
    duration_hours: float = Field(default=4.0, gt=0.0, le=720.0)


class ReservationsListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    reservations: tuple[ParkingReservation, ...]
    count: int = Field(ge=0)


class CameraWallTile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    camera_id: str
    name: str
    gate_direction: CameraGateDirection
    country_code: str
    enabled: bool
    last_plate: str | None = None
    last_action: str | None = None
    last_timestamp_ms: int | None = None
    tamper_alert: bool = False


class CameraWallResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tiles: tuple[CameraWallTile, ...]
    count: int = Field(ge=0)


class CustomGateRuleCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1, max_length=80)
    condition_type: GateRuleConditionType
    condition_value: str = Field(min_length=1, max_length=100)
    action_type: GateRuleActionType = "create_urgent_note"
    enabled: bool = True


class CustomGateRulesListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rules: tuple[CustomGateRule, ...]
    count: int = Field(ge=0)


class CustomGateRuleRemoveResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str
    removed: bool


class CustomGateRuleEvaluateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    event_type: PluginEventType = "parking_entry"
    plate_text: str = Field(default="34TST01", max_length=32)
    country_code: str = Field(default="TR", min_length=2, max_length=4)
    timestamp_ms: int | None = Field(default=None, ge=0)


class CustomGateRuleEvaluateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    matches: tuple[CustomGateRuleMatch, ...]
    count: int = Field(ge=0)


class MaintenanceHistoryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    runs: tuple[MaintenanceRunReport, ...]
    count: int = Field(ge=0)


class ValetCheckInRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    country_code: str = Field(default="TR", min_length=2, max_length=4)
    key_slot: str = Field(default="K-01", min_length=1, max_length=16)
    park_spot: str = Field(default="V-01", min_length=1, max_length=16)
    driver_name: str = Field(default="Valet Staff", min_length=1, max_length=64)
    customer_phone: str = Field(default="", max_length=32)


class ValetTicketsListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tickets: tuple[ValetTicket, ...]
    count: int = Field(ge=0)


class FavoritePlateCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    country_code: str = Field(default="TR", min_length=2, max_length=4)
    label: str = Field(default="", max_length=64)
    default_zone: str = Field(default="MAIN", min_length=1, max_length=16)


class FavoritePlatesListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    favorites: tuple[FavoritePlateShortcut, ...]
    count: int = Field(ge=0)


class FavoritePlateRemoveResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str
    removed: bool


class IncidentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(default="", max_length=32)
    country_code: str = Field(default="TR", min_length=2, max_length=4)
    category: str = Field(default="gate_incident", min_length=1, max_length=48)
    severity: IncidentSeverity = "medium"
    reported_by: str = Field(default="operator", min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=600)
    camera_id: str = Field(default="gate-main", min_length=1, max_length=32)


class IncidentResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    resolution_note: str = Field(default="Resolved by operator", max_length=400)


class IncidentsListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    incidents: tuple[SecurityIncidentReport, ...]
    count: int = Field(ge=0)


class DatabaseEngineStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    health: DatabaseHealthStatus
    migrations: MigrationStatusReport


class PaginatedAuditQueryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    records: tuple[PredictionAuditRecord, ...]
    meta: PageMeta


class PaginatedTicketsQueryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tickets: tuple[ParkingTicketRecord, ...]
    meta: PageMeta


class PaginatedIncidentsQueryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    incidents: tuple[SecurityIncidentReport, ...]
    meta: PageMeta


class ReservationCancelResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    reservation_id: str
    cancelled: bool


class SiteCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    site_id: str = Field(min_length=1, max_length=48)
    name: str = Field(min_length=1, max_length=120)
    address: str = Field(default="", max_length=200)
    capacity: int = Field(default=100, ge=1)
    timezone: str = Field(default="Europe/Istanbul", min_length=1, max_length=64)
    currency: str = Field(default="TRY", min_length=3, max_length=8)


class SitesListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sites: tuple[ParkingSite, ...]
    count: int


class SiteDeleteResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    site_id: str
    deleted: bool


class JobEnqueueRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    job_type: str = Field(min_length=1, max_length=64)
    payload: dict[str, Any] = Field(default_factory=dict)
    max_attempts: int = Field(default=3, ge=1, le=20)
    delay_ms: int = Field(default=0, ge=0)


class JobListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    jobs: tuple[BackgroundJobRecord, ...]
    stats: JobQueueStats
    count: int


class JobProcessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    limit: int = Field(default=10, ge=1, le=100)
    now_epoch_ms: int | None = None


class JobProcessResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    processed: tuple[BackgroundJobRecord, ...]
    count: int
    stats: JobQueueStats


class DatabaseSnapshotCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    db_name: Literal["audit", "domain", "auth"] = "domain"
    max_snapshots: int = Field(default=5, ge=1, le=50)


class DatabaseRestoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    db_name: Literal["audit", "domain", "auth"] = "domain"
    snapshot_name: str | None = None
    backup_base64: str | None = None


class DatabaseRestoreResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    db_name: str
    restored_bytes: int = Field(ge=0)
    integrity_ok: bool


class SiteWatchlistUpsertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    country_code: str = Field(default="TR", min_length=2, max_length=8)
    category: Literal["allowlist", "denylist", "vip"] = "allowlist"
    reason: str = Field(default="", max_length=200)


class SiteWatchlistResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    site_id: str
    entries: tuple[TenantWatchlistEntry, ...]
    count: int


class SiteWatchlistRemoveResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    site_id: str
    plate_text: str
    removed: bool


class WorkerToggleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    enabled: bool


class NotificationConfigUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    telegram_enabled: bool = False
    telegram_bot_token: str | None = None
    telegram_chat_id: str = ""
    email_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: str | None = None
    smtp_from: str = ""
    smtp_to: str = ""
    smtp_use_tls: bool = True
    message_template: str | None = None


class NotificationTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    message: str = Field(default="Plate-Vision test alert", min_length=1, max_length=500)


class NotificationStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    config: NotificationConfigPublic
    deliveries: tuple[NotificationDeliveryRecord, ...]
    count: int


class NotificationDispatchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    deliveries: tuple[NotificationDeliveryRecord, ...]
    sent_count: int


class NotificationRetryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    original_delivery_id: str
    delivery: NotificationDeliveryRecord


class SlotAssignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    status: Literal["occupied", "reserved", "ev_charging"] = "occupied"


class SlotStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: SlotStatus
    plate_text: str = ""


class SlotSearchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    query: str
    matches: tuple[ParkingSlot, ...]
    count: int


class EvSessionStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    charger_id: str = Field(min_length=2, max_length=24)
    plate_text: str = Field(min_length=2, max_length=32)


class EvSessionStopRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kwh_delivered: float = Field(ge=0.0)
    idle_minutes: float = Field(default=0.0, ge=0.0)


class EvChargerUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: ChargerStatus | None = None
    rate_per_kwh: float | None = Field(default=None, gt=0.0)
    idle_fee_per_min: float | None = Field(default=None, ge=0.0)


class CarWashOrderCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    package_code: WashPackageCode = "interior_exterior"
    notes: str = Field(default="", max_length=240)


class CarWashStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: WashOrderStatus


class VoucherCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str = Field(min_length=3, max_length=32)
    partner_name: str = Field(min_length=1, max_length=80)
    discount_type: VoucherDiscountType = "free_hours"
    discount_value: float = Field(gt=0.0)
    max_uses: int = Field(default=100, ge=1)
    expires_epoch_ms: int | None = None


class VoucherToggleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    active: bool


class VoucherRedeemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str = Field(min_length=3, max_length=32)
    plate_text: str = Field(min_length=2, max_length=32)
    base_amount: float = Field(ge=0.0)
    hourly_rate: float = Field(default=50.0, gt=0.0)


class EmergencyActivateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    reason: EmergencyReason = "fire"
    triggered_by: str = Field(default="admin", min_length=1, max_length=64)
    note: str = Field(default="", max_length=240)
    banner_message: str = Field(default="", max_length=200)


class EmergencyDeactivateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    triggered_by: str = Field(default="admin", min_length=1, max_length=64)
    note: str = Field(default="", max_length=240)


class VehicleInspectionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    inspector: str = Field(default="operator", min_length=1, max_length=64)
    damaged_zones: tuple[str, ...] = ()
    severity: DamageSeverity = "minor_scratch"
    notes: str = Field(default="", max_length=300)


class LostFoundCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    title: str = Field(min_length=1, max_length=120)
    category: str = Field(default="personal", max_length=48)
    location_found: str = Field(min_length=1, max_length=120)
    plate_text: str = Field(default="", max_length=32)
    notes: str = Field(default="", max_length=300)


class LostFoundStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: LostFoundStatus
    claimed_by: str = Field(default="", max_length=80)
    notes: str = Field(default="", max_length=300)


class RetrievalCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    ticket_code: str = Field(default="", max_length=40)
    pickup_gate: str = Field(default="Ana Kapi", max_length=60)
    eta_minutes: int = Field(default=5, ge=0, le=180)


class RetrievalUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: RetrievalStatus
    valet_runner: str = Field(default="", max_length=60)
    eta_minutes: int | None = Field(default=None, ge=0, le=180)


class CorporateAccountCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    company_name: str = Field(min_length=1, max_length=100)
    tax_id: str = Field(default="", max_length=32)
    vehicle_quota: int = Field(default=10, ge=1)
    monthly_rate_per_vehicle: float = Field(default=1500.0, gt=0.0)


class CorporatePlateAddRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)


class CorporateInvoiceCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    account_id: str = Field(min_length=3, max_length=32)
    billing_period: str = Field(min_length=3, max_length=20)


class CorporateInvoiceStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: InvoiceStatus


class ClearanceEvaluateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    vehicle_class: VehicleClass = "sedan"
    height_cm: int = Field(ge=50, le=600)
    has_lpg: bool = False


class ClearancePolicyUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    max_height_cm: int = Field(ge=100, le=500)
    block_lpg_indoor: bool = True
    block_trucks_indoor: bool = True
    outdoor_zone_label: str = Field(default="Acik Otopark", max_length=60)


class SurgeRuleCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1, max_length=80)
    min_occupancy_pct: float = Field(default=80.0, ge=0.0, le=100.0)
    multiplier: float = Field(default=1.25, ge=1.0, le=5.0)
    event_tag: str = Field(default="", max_length=40)


class SurgeRuleToggleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    active: bool


class SurgeQuoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    base_hourly_rate: float = Field(default=50.0, gt=0.0)
    hours: float = Field(default=2.0, gt=0.0)
    occupancy_pct: float = Field(default=85.0, ge=0.0, le=100.0)
    event_tag: str = Field(default="", max_length=40)


class PosPaymentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    amount: float = Field(gt=0.0)
    method: PaymentMethod = "cash"
    category: str = Field(default="parking", max_length=40)
    operator_name: str = Field(default="operator", max_length=60)
    reference: str = Field(default="", max_length=60)


class CashReconcileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    operator_name: str = Field(default="operator", max_length=60)
    counted_cash: float = Field(ge=0.0)
    note: str = Field(default="", max_length=240)


class AssetTicketCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    asset_code: str = Field(min_length=1, max_length=32)
    asset_type: AssetType = "barrier"
    title: str = Field(min_length=1, max_length=160)
    priority: TicketPriority = "medium"
    next_pm_date: str = Field(default="", max_length=20)


class AssetTicketUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: MaintenanceTicketStatus
    technician: str = Field(default="", max_length=60)
    next_pm_date: str = Field(default="", max_length=20)


class DeliveryPassCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    company_name: str = Field(min_length=1, max_length=80)
    delivery_type: DeliveryType = "courier"
    target_block: str = Field(default="A Blok", max_length=40)
    allowed_minutes: int = Field(default=30, ge=5, le=240)


class BayAllocationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    slot_id: str = Field(min_length=2, max_length=24)
    plate_text: str = Field(min_length=2, max_length=32)
    role: BaySlotRole = "office_day"
    day_of_week: str = Field(default="daily", max_length=20)
    start_hour: int = Field(default=8, ge=0, le=23)
    end_hour: int = Field(default=18, ge=1, le=24)


class BayAllocationDeleteResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    allocation_id: str
    deleted: bool


class FeeDisputeCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    reason: DisputeReason = "plate_misread"
    charged_amount: float = Field(gt=0.0)
    requested_refund: float = Field(gt=0.0)
    description: str = Field(default="", max_length=300)


class FeeDisputeResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["approved_refund", "rejected"]
    approved_refund: float = Field(default=0.0, ge=0.0)
    reviewer: str = Field(default="admin", max_length=60)
    resolution_note: str = Field(default="", max_length=240)


class AirReadingCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    floor: str = Field(min_length=1, max_length=16)
    co_ppm: float = Field(ge=0.0, le=1000.0)
    temperature_c: float = Field(default=22.0, ge=-40.0, le=80.0)
    humidity_pct: float = Field(default=45.0, ge=0.0, le=100.0)


class VentilationModeUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    mode: VentilationMode
    lighting_pct: int = Field(default=100, ge=0, le=100)


class AbandonedCaseCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    location_slot: str = Field(min_length=1, max_length=32)
    days_parked: int = Field(ge=1, le=3650)
    notes: str = Field(default="", max_length=240)


class AbandonedStageUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    stage: AbandonedStage
    notes: str = Field(default="", max_length=240)


class AccessibilityCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plate_text: str = Field(min_length=2, max_length=32)
    need_type: AssistanceNeed = "wheelchair"
    location: str = Field(min_length=1, max_length=80)
    notes: str = Field(default="", max_length=240)


class AccessibilityUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: AssistanceStatus
    attendant: str = Field(default="", max_length=60)
    assigned_bay: str = Field(default="", max_length=24)


class CloudOcrConfigUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: CloudApiProvider = "plate_recognizer"
    endpoint_url: str | None = None
    api_key: str | None = None
    activate_backend: bool = True


class CloudOcrStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    inference_backend: str
    cloud_active: bool
    provider: CloudApiProvider
    endpoint_url: str
    has_api_key: bool
    stats: CloudApiStats


class CloudOcrTestResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    result: CloudApiTestResult


__all__ = [
    "AbandonedCaseCreateRequest",
    "AbandonedStageUpdateRequest",
    "AccessibilityCreateRequest",
    "AccessibilityUpdateRequest",
    "ActiveLearningClearResponse",
    "ActiveLearningExportRequest",
    "ActiveLearningExportResponse",
    "ActiveLearningQueueResponse",
    "ActiveLearningReviewRequest",
    "ActiveLearningReviewedExportRequest",
    "ActiveLearningReviewedResponse",
    "AirReadingCreateRequest",
    "AnnotatedPredictRequest",
    "AnnotatedPredictResponse",
    "AnomalyEvaluateRequest",
    "AnomalyEvaluateResponse",
    "AnomalyRuleCreateRequest",
    "AnomalyRuleRemoveResponse",
    "AnomalyRulesResponse",
    "AssetTicketCreateRequest",
    "AssetTicketUpdateRequest",
    "AuditLogResponse",
    "AuditPruneResponse",
    "AuthAuditLogItem",
    "AuthAuditLogsResponse",
    "AuthLoginRequest",
    "AuthLoginResponse",
    "AuthLogoutResponse",
    "AuthPasswordChangeRequest",
    "AuthSelfPasswordChangeRequest",
    "AuthUserCreateRequest",
    "AuthUserDeleteResponse",
    "AuthUserResponse",
    "AuthUserStatusRequest",
    "AuthUserSummary",
    "AuthUserUnlockResponse",
    "AuthUsersListResponse",
    "BatchPredictRequest",
    "BatchPredictResponse",
    "BayAllocationCreateRequest",
    "BayAllocationDeleteResponse",
    "CacheClearResponse",
    "CacheStatsResponse",
    "CameraFrameScanRequest",
    "CameraFrameScanResponse",
    "CameraHistoryResponse",
    "CameraListResponse",
    "CameraRegisterRequest",
    "CameraRemoveResponse",
    "CameraTamperAlertsResponse",
    "CameraTamperCheckRequest",
    "CameraTriggerPlateRequest",
    "CameraWallResponse",
    "CameraWallTile",
    "CarWashOrderCreateRequest",
    "CarWashStatusUpdateRequest",
    "CashReconcileRequest",
    "ClearanceEvaluateRequest",
    "ClearancePolicyUpdateRequest",
    "CloudOcrConfigUpdateRequest",
    "CloudOcrStatusResponse",
    "CloudOcrTestResponse",
    "CorporateAccountCreateRequest",
    "CorporateInvoiceCreateRequest",
    "CorporateInvoiceStatusRequest",
    "CorporatePlateAddRequest",
    "CorridorCheckpointEventRequest",
    "CountryAutoDetectRequest",
    "CountryProfilesResponse",
    "CustomGateRuleCreateRequest",
    "CustomGateRuleEvaluateRequest",
    "CustomGateRuleEvaluateResponse",
    "CustomGateRuleRemoveResponse",
    "CustomGateRulesListResponse",
    "DatabaseEngineStatusResponse",
    "DatabaseRestoreRequest",
    "DatabaseRestoreResponse",
    "DatabaseSnapshotCreateRequest",
    "DeliveryPassCreateRequest",
    "DriftEvaluationRequest",
    "EmergencyActivateRequest",
    "EmergencyDeactivateRequest",
    "EnforcementEvaluateRequest",
    "EnforcementEvaluateResponse",
    "EnforcementExemptRequest",
    "EnforcementExemptResponse",
    "EnforcementRuleRegisterRequest",
    "EnforcementTicketsResponse",
    "EvChargerUpdateRequest",
    "EvSessionStartRequest",
    "EvSessionStopRequest",
    "ExecutiveReportResponse",
    "FavoritePlateCreateRequest",
    "FavoritePlateRemoveResponse",
    "FavoritePlatesListResponse",
    "FeeDisputeCreateRequest",
    "FeeDisputeResolveRequest",
    "FleetCheckInRequest",
    "FleetCheckOutRequest",
    "GateHardwareConfigRequest",
    "GateHardwarePulseRequest",
    "GateHardwareStatusResponse",
    "HealthStatusResponse",
    "ImageQualityAssessRequest",
    "IncidentCreateRequest",
    "IncidentResolveRequest",
    "IncidentsListResponse",
    "JobEnqueueRequest",
    "JobListResponse",
    "JobProcessRequest",
    "JobProcessResponse",
    "JourneyQueryRequest",
    "LezInspectRequest",
    "LostFoundCreateRequest",
    "LostFoundStatusUpdateRequest",
    "MaintenanceHistoryResponse",
    "NotificationConfigUpdateRequest",
    "NotificationDispatchResponse",
    "NotificationRetryResponse",
    "NotificationStatusResponse",
    "NotificationTestRequest",
    "OperatorNoteCreateRequest",
    "OperatorNoteRemoveResponse",
    "OperatorNotesResponse",
    "OperatorPluginRunRequest",
    "OperatorPluginsListResponse",
    "OperatorShiftPerformanceItem",
    "PaginatedAuditQueryResponse",
    "PaginatedIncidentsQueryResponse",
    "PaginatedTicketsQueryResponse",
    "ParkingGateEventRequest",
    "ParkingStatusResponse",
    "ParkingSubscriptionCreateRequest",
    "ParkingSubscriptionRemoveResponse",
    "ParkingSubscriptionsResponse",
    "ParkingTariffUpdateRequest",
    "ParkingTicketDetailResponse",
    "ParkingTicketsListResponse",
    "ParkingZoneUpsertRequest",
    "ParkingZonesResponse",
    "PlateFormatValidateRequest",
    "PlateFormatValidateResponse",
    "PluginConfigUpdateRequest",
    "PluginListResponse",
    "PluginLogsResponse",
    "PluginTestRequest",
    "PluginToggleRequest",
    "PosPaymentCreateRequest",
    "PrivacyRedactRequest",
    "PrivacyRedactResponse",
    "ReadinessStatusResponse",
    "RealtimeEventsResponse",
    "ReservationCancelResponse",
    "ReservationCreateRequest",
    "ReservationsListResponse",
    "RetrievalCreateRequest",
    "RetrievalUpdateRequest",
    "ServiceInfoResponse",
    "ShadowClearResponse",
    "ShadowRecordsResponse",
    "ShiftCloseRequest",
    "ShiftOpenRequest",
    "ShiftPerformanceResponse",
    "ShiftsListResponse",
    "SinglePredictRequest",
    "SiteCreateRequest",
    "SiteDeleteResponse",
    "SiteWatchlistRemoveResponse",
    "SiteWatchlistResponse",
    "SiteWatchlistUpsertRequest",
    "SitesListResponse",
    "SlotAssignRequest",
    "SlotSearchResponse",
    "SlotStatusUpdateRequest",
    "StructuredErrorResponse",
    "SurgeQuoteRequest",
    "SurgeRuleCreateRequest",
    "SurgeRuleToggleRequest",
    "TicketCheckoutRequest",
    "TicketCheckoutResponse",
    "TollAccountRegisterRequest",
    "TollPassageRequest",
    "TollTopUpRequest",
    "ValetCheckInRequest",
    "ValetTicketsListResponse",
    "VehicleInspectionCreateRequest",
    "VehicleProfileResponse",
    "VentilationModeUpdateRequest",
    "VideoAnalyticsPredictRequest",
    "VideoAnalyticsPredictResponse",
    "VideoPredictRequest",
    "VisitorPassCreateRequest",
    "VisitorPassRemoveResponse",
    "VisitorPassesResponse",
    "VoucherCreateRequest",
    "VoucherRedeemRequest",
    "VoucherToggleRequest",
    "WatchlistBulkCreateRequest",
    "WatchlistCheckRequest",
    "WatchlistCheckResponse",
    "WatchlistEntriesResponse",
    "WatchlistEntryCreateRequest",
    "WatchlistRemoveResponse",
    "WebhookDeliveriesResponse",
    "WebhookReplayResponse",
    "WebhookTestRequest",
    "WorkerToggleRequest",
]
