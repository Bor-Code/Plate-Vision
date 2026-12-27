import base64
import binascii
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from plate_vision.config.schema import ServingConfig
from plate_vision.data.active_learning import ActiveLearningQueue
from plate_vision.data.profiles import get_country_profile
from plate_vision.db import (
    BackgroundJobRecord,
    DatabaseEngine,
    JobQueueManager,
    MigrationRunner,
    SiteRegistryManager,
)
from plate_vision.evaluation.monitoring import DriftDetector
from plate_vision.evaluation.shadow import ShadowPipelineRunner
from plate_vision.export.runtime import OnnxDetectorRuntime, OnnxRecognizerRuntime
from plate_vision.pipeline.cloud_api_backend import CloudApiAlprPipeline, CloudApiConfig
from plate_vision.pipeline.fast_alpr_backend import (
    DEFAULT_FAST_ALPR_OCR_MODEL,
    DEFAULT_FAST_ALPR_VIDEO_DETECTOR_MODEL,
    FastAlprConfig,
    FastAlprPipeline,
)
from plate_vision.pipeline.runner import (
    PipelineInferenceResult,
    PlatePipelineProtocol,
    PlatePredictionResult,
    PlateVisionPipeline,
)
from plate_vision.pipeline.watchlist import WatchlistMatcher
from plate_vision.plugins.favorites import FavoritePlatesStore
from plate_vision.plugins.operator_tools import OperatorNoteStore
from plate_vision.plugins.registry import PluginManager, create_default_plugin_manager
from plate_vision.serving.abandoned import AbandonedVehicleTracker
from plate_vision.serving.accessibility import AccessibilityAssistanceManager
from plate_vision.serving.alert_rules import AnomalyRuleEngine
from plate_vision.serving.assets import AssetMaintenanceManager
from plate_vision.serving.auth import SessionManager
from plate_vision.serving.bay_sharing import SharedBayScheduler
from plate_vision.serving.car_wash import CarWashManager
from plate_vision.serving.clearance import VehicleClearanceGuard
from plate_vision.serving.corporate import CorporateAccountManager
from plate_vision.serving.deliveries import DeliveryFastPassManager
from plate_vision.serving.disputes import FeeDisputeManager
from plate_vision.serving.emergency import EmergencyEvacuationManager
from plate_vision.serving.environment import GarageEnvironmentMonitor
from plate_vision.serving.ev_charging import EvChargingManager
from plate_vision.serving.events import RealtimeEventHub
from plate_vision.serving.gate_bridge import GateHardwareBridge
from plate_vision.serving.incidents import IncidentManager
from plate_vision.serving.inspections import InspectionAndLostFoundManager
from plate_vision.serving.metrics import PrometheusMetricsRegistry
from plate_vision.serving.notifications import AlertNotificationDispatcher
from plate_vision.serving.pos_ledger import PosLedgerManager
from plate_vision.serving.retrieval import VehicleRetrievalManager
from plate_vision.serving.schemas import SinglePredictRequest
from plate_vision.serving.security import SlidingWindowRateLimiter
from plate_vision.serving.shifts import ShiftManager
from plate_vision.serving.slot_map import ParkingSlotMapManager
from plate_vision.serving.surge_pricing import DynamicSurgePricingEngine
from plate_vision.serving.tickets import ParkingTicketManager
from plate_vision.serving.uptime import UptimeMonitor
from plate_vision.serving.vouchers import ParkingVoucherManager
from plate_vision.serving.webhooks import (
    AlertEventType,
    WebhookAlertDispatcher,
    WebhookAlertEvent,
)
from plate_vision.utils.exceptions import InvalidInputError
from plate_vision.utils.storage import (
    PredictionStorageProtocol,
    build_audit_record,
    compute_payload_sha256,
)
from plate_vision.video.cameras import CameraRegistryManager
from plate_vision.video.corridor import HighwayCorridorMonitor
from plate_vision.video.enforcement import TrafficEnforcementEngine
from plate_vision.video.fleet import FleetTerminalController
from plate_vision.video.journey import MultiCameraJourneyTracker
from plate_vision.video.lez import LowEmissionZoneInspector
from plate_vision.video.parking import ParkingLotManager
from plate_vision.video.processor import VideoFrameInput
from plate_vision.video.reservations import ReservationManager
from plate_vision.video.tamper import CameraTamperMonitor
from plate_vision.video.toll import TollGantryEngine
from plate_vision.video.valet import ValetManager


def _resolve_fast_alpr_pipeline_cls() -> Any:
    app_mod = sys.modules.get("plate_vision.serving.app")
    if app_mod is not None:
        patched = getattr(app_mod, "FastAlprPipeline", None)
        if patched is not None:
            return patched
    return FastAlprPipeline


def load_pipeline_from_config(config: ServingConfig) -> PlatePipelineProtocol:
    if config.inference_backend == "cloud_api":
        cloud_cfg = CloudApiConfig(
            provider=config.cloud_ocr_provider,
            endpoint_url=config.cloud_ocr_url,
            api_key=config.cloud_ocr_api_key,
            timeout_seconds=max(config.timeout_seconds, 10.0),
        )
        return CloudApiAlprPipeline(
            config=cloud_cfg,
            max_payload_bytes=config.max_payload_bytes,
        )
    if config.inference_backend == "fast_alpr":
        alpr_config = FastAlprConfig(
            detector_model=config.fast_alpr_detector_model,
            ocr_model=config.fast_alpr_ocr_model,
        )
        fast_alpr_cls = _resolve_fast_alpr_pipeline_cls()
        pipeline: PlatePipelineProtocol = fast_alpr_cls(
            config=alpr_config,
            max_payload_bytes=config.max_payload_bytes,
            timeout_seconds=max(config.timeout_seconds, 15.0),
        )
        return pipeline
    detector = OnnxDetectorRuntime(config.detector_onnx_path)
    recognizer = OnnxRecognizerRuntime(config.recognizer_onnx_path)
    return PlateVisionPipeline(
        detector=detector,
        recognizer=recognizer,
        max_payload_bytes=config.max_payload_bytes,
        timeout_seconds=config.timeout_seconds,
    )


def decode_base64_payload(
    image_base64: str,
    mime_type: str,
    config: ServingConfig,
) -> bytes:
    if mime_type not in config.allowed_mime_types:
        raise InvalidInputError(
            f"Unsupported MIME type: {mime_type}",
            details={
                "mime_type": mime_type,
                "allowed_mime_types": list(config.allowed_mime_types),
            },
        )
    try:
        raw = base64.b64decode(image_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise InvalidInputError(
            "Invalid base64 image encoding",
            details={"reason": str(exc)},
        ) from exc
    if not raw:
        raise InvalidInputError("Decoded image payload is empty")
    if len(raw) > config.max_payload_bytes:
        raise InvalidInputError(
            f"Payload size {len(raw)} exceeds limit {config.max_payload_bytes}",
            details={
                "payload_bytes": len(raw),
                "max_payload_bytes": config.max_payload_bytes,
            },
        )
    return raw


def filter_video_frame_plates(
    plates: tuple[PlatePredictionResult, ...],
    *,
    image_width: int,
    image_height: int,
    min_confidence: float,
    min_detector_confidence: float,
    min_plate_width: float,
    min_plate_height: float,
    min_plate_length: int,
) -> tuple[PlatePredictionResult, ...]:
    kept: list[PlatePredictionResult] = []
    edge_margin = 2.0
    max_x = float(image_width) - edge_margin
    max_y = float(image_height) - edge_margin
    for plate in plates:
        if plate.detection_confidence < min_detector_confidence:
            continue
        if plate.combined_confidence < min_confidence:
            continue
        if plate.bbox.width < min_plate_width or plate.bbox.height < min_plate_height:
            continue
        if not plate.is_valid_format and len(plate.plate_text) < min_plate_length:
            continue
        is_edge_clipped = (
            plate.bbox.x_min <= edge_margin
            or plate.bbox.y_min <= edge_margin
            or plate.bbox.x_max >= max_x
            or plate.bbox.y_max >= max_y
        )
        if not plate.is_valid_format and is_edge_clipped:
            continue
        kept.append(plate)
    return tuple(kept)


def predict_bytes_with_optional_country(
    runner: PlatePipelineProtocol,
    raw_bytes: bytes,
    country_code: str | None,
) -> tuple[PipelineInferenceResult, bool]:
    hits_before = runner.cache.hits if runner.cache is not None else 0
    if isinstance(runner, FastAlprPipeline | CloudApiAlprPipeline):
        result = runner.predict_bytes(raw_bytes, country_code=country_code)
    elif country_code is None or not isinstance(runner, PlateVisionPipeline):
        result = runner.predict_bytes(raw_bytes)
    else:
        profile = get_country_profile(country_code)
        scoped_runner = PlateVisionPipeline(
            detector=runner.detector,
            recognizer=runner.recognizer,
            profile=profile,
            max_payload_bytes=runner.max_payload_bytes,
            timeout_seconds=runner.timeout_seconds,
            min_plate_width=runner.min_plate_width,
            min_plate_height=runner.min_plate_height,
            target_crop_width=runner.target_crop_width,
            target_crop_height=runner.target_crop_height,
            confidence_threshold=runner.confidence_threshold,
            iou_threshold=runner.iou_threshold,
            max_detections=runner.max_detections,
            require_detection=runner.require_detection,
            use_beam_search=runner.use_beam_search,
            clock=runner.clock,
            cache=runner.cache,
            storage=runner.storage,
        )
        result = scoped_runner.predict_bytes(raw_bytes)
    hits_after = runner.cache.hits if runner.cache is not None else 0
    return result, hits_after > hits_before


@dataclass
class ServingState:
    config: ServingConfig
    metrics: PrometheusMetricsRegistry
    rate_limiter: SlidingWindowRateLimiter
    storage: PredictionStorageProtocol
    watchlist: WatchlistMatcher
    drift_detector: DriftDetector | None
    parking: ParkingLotManager
    corridor: HighwayCorridorMonitor
    lez: LowEmissionZoneInspector
    journey: MultiCameraJourneyTracker
    tamper: CameraTamperMonitor
    fleet: FleetTerminalController
    toll: TollGantryEngine
    enforcement: TrafficEnforcementEngine
    webhook_dispatcher: WebhookAlertDispatcher | None
    active_learning_queue: ActiveLearningQueue
    shadow_runner: ShadowPipelineRunner | None
    session_manager: SessionManager | None = None
    cameras: CameraRegistryManager = field(default_factory=CameraRegistryManager)
    event_hub: RealtimeEventHub = field(default_factory=RealtimeEventHub)
    shifts: ShiftManager = field(default_factory=ShiftManager)
    alert_rules: AnomalyRuleEngine = field(default_factory=AnomalyRuleEngine)
    gate_bridge: GateHardwareBridge = field(default_factory=GateHardwareBridge)
    plugins: PluginManager = field(default_factory=create_default_plugin_manager)
    operator_notes: OperatorNoteStore = field(default_factory=OperatorNoteStore)
    favorites: FavoritePlatesStore = field(default_factory=FavoritePlatesStore)
    incidents: IncidentManager = field(default_factory=IncidentManager)
    tickets: ParkingTicketManager = field(default_factory=ParkingTicketManager)
    reservations: ReservationManager = field(default_factory=ReservationManager)
    valet: ValetManager = field(default_factory=ValetManager)
    db_engine: DatabaseEngine = field(default_factory=DatabaseEngine)
    db_migrations: MigrationRunner | None = None
    sites: SiteRegistryManager | None = None
    job_queue: JobQueueManager | None = None
    slot_map: ParkingSlotMapManager | None = None
    ev_charging: EvChargingManager | None = None
    car_wash: CarWashManager | None = None
    vouchers: ParkingVoucherManager | None = None
    emergency: EmergencyEvacuationManager | None = None
    inspections: InspectionAndLostFoundManager | None = None
    retrieval: VehicleRetrievalManager | None = None
    corporate: CorporateAccountManager | None = None
    clearance: VehicleClearanceGuard | None = None
    surge_pricing: DynamicSurgePricingEngine | None = None
    pos_ledger: PosLedgerManager | None = None
    assets: AssetMaintenanceManager | None = None
    deliveries: DeliveryFastPassManager | None = None
    bay_sharing: SharedBayScheduler | None = None
    disputes: FeeDisputeManager | None = None
    environment: GarageEnvironmentMonitor | None = None
    abandoned: AbandonedVehicleTracker | None = None
    accessibility: AccessibilityAssistanceManager | None = None
    worker: Any = None
    notifications: AlertNotificationDispatcher = field(default_factory=AlertNotificationDispatcher)
    uptime_monitor: UptimeMonitor = field(default_factory=UptimeMonitor)
    injected_pipeline: PlatePipelineProtocol | None = None
    active_pipeline: PlatePipelineProtocol | None = None
    active_fast_video_pipeline: PlatePipelineProtocol | None = None
    _pipeline_lock: threading.Lock = field(default_factory=threading.Lock)

    def __post_init__(self) -> None:
        if self.active_pipeline is None and self.injected_pipeline is not None:
            self.active_pipeline = self.injected_pipeline
        if self.db_migrations is None:
            self.db_migrations = MigrationRunner(self.db_engine)
        if self.sites is None:
            self.sites = SiteRegistryManager(self.db_engine)
        if self.job_queue is None:
            self.job_queue = JobQueueManager(self.db_engine)
        if self.slot_map is None:
            self.slot_map = ParkingSlotMapManager(self.db_engine)
        if self.ev_charging is None:
            self.ev_charging = EvChargingManager(self.db_engine)
        if self.car_wash is None:
            self.car_wash = CarWashManager(self.db_engine)
        if self.vouchers is None:
            self.vouchers = ParkingVoucherManager(self.db_engine)
        if self.emergency is None:
            self.emergency = EmergencyEvacuationManager(self.db_engine)
        if self.inspections is None:
            self.inspections = InspectionAndLostFoundManager(self.db_engine)
        if self.retrieval is None:
            self.retrieval = VehicleRetrievalManager(self.db_engine)
        if self.corporate is None:
            self.corporate = CorporateAccountManager(self.db_engine)
        if self.clearance is None:
            self.clearance = VehicleClearanceGuard(self.db_engine)
        if self.surge_pricing is None:
            self.surge_pricing = DynamicSurgePricingEngine(self.db_engine)
        if self.pos_ledger is None:
            self.pos_ledger = PosLedgerManager(self.db_engine)
        if self.assets is None:
            self.assets = AssetMaintenanceManager(self.db_engine)
        if self.deliveries is None:
            self.deliveries = DeliveryFastPassManager(self.db_engine)
        if self.bay_sharing is None:
            self.bay_sharing = SharedBayScheduler(self.db_engine)
        if self.disputes is None:
            self.disputes = FeeDisputeManager(self.db_engine)
        if self.environment is None:
            self.environment = GarageEnvironmentMonitor(self.db_engine)
        if self.abandoned is None:
            self.abandoned = AbandonedVehicleTracker(self.db_engine)
        if self.accessibility is None:
            self.accessibility = AccessibilityAssistanceManager(self.db_engine)

    def execute_background_job(self, job: BackgroundJobRecord) -> str:
        if job.job_type == "audit_digest":
            total_records = len(self.storage.list_records(limit=1000))
            return (
                f"audit_digest: {total_records} records, occupancy={self.parking.occupancy_count}"
            )
        if job.job_type == "site_summary_sync":
            site_count = len(self.sites.list_sites()) if self.sites is not None else 0
            return f"site_summary_sync: synced {site_count} sites"
        if job.job_type == "db_checkpoint":
            health = self.db_engine.health_check()
            return f"db_checkpoint: dialect={health.dialect} wal={health.wal_mode}"
        if job.job_type == "fail_test":
            raise RuntimeError(str(job.payload.get("error", "simulated worker failure")))
        raise ValueError(f"Unsupported background job type: {job.job_type}")

    def resolve_pipeline(self) -> PlatePipelineProtocol:
        if self.active_pipeline is not None:
            return self.active_pipeline
        with self._pipeline_lock:
            if self.active_pipeline is None:
                self.active_pipeline = load_pipeline_from_config(self.config)
            return self.active_pipeline

    def resolve_video_frame_pipeline(self, *, fast_mode: bool) -> PlatePipelineProtocol:
        if (
            not fast_mode
            or self.injected_pipeline is not None
            or self.config.inference_backend != "fast_alpr"
        ):
            return self.resolve_pipeline()
        if self.active_fast_video_pipeline is not None:
            return self.active_fast_video_pipeline
        with self._pipeline_lock:
            if self.active_fast_video_pipeline is None:
                fast_cfg = FastAlprConfig(
                    detector_model=DEFAULT_FAST_ALPR_VIDEO_DETECTOR_MODEL,
                    ocr_model=self.config.fast_alpr_ocr_model or DEFAULT_FAST_ALPR_OCR_MODEL,
                    detector_conf_thresh=0.35,
                    onnx_num_threads=6,
                )
                fast_alpr_cls = _resolve_fast_alpr_pipeline_cls()
                fast_pipeline: PlatePipelineProtocol = fast_alpr_cls(
                    config=fast_cfg,
                    max_payload_bytes=self.config.max_payload_bytes,
                    timeout_seconds=max(self.config.timeout_seconds, 15.0),
                )
                self.active_fast_video_pipeline = fast_pipeline
            return self.active_fast_video_pipeline

    def persist_audit_if_needed(
        self,
        *,
        runner: PlatePipelineProtocol,
        raw_bytes: bytes,
        result: PipelineInferenceResult,
        country_code: str | None,
        cached: bool,
    ) -> None:
        if runner.storage is self.storage:
            return
        resolved_country = (
            country_code.strip().upper() if country_code is not None else runner.country_code
        )
        record = build_audit_record(
            raw_bytes,
            country_code=resolved_country,
            plate_texts=tuple(p.plate_text for p in result.plates),
            confidences=tuple(p.combined_confidence for p in result.plates),
            latency_ms=result.latency_ms,
            cached=cached,
        )
        self.storage.save(record)

    def dispatch_watchlist_webhooks(
        self,
        result: PipelineInferenceResult,
        *,
        route: str,
    ) -> None:
        for plate in result.plates:
            matches = self.watchlist.check(plate.plate_text, country_code=plate.country_code)
            if not matches:
                continue
            cats = ", ".join(match.entry.category.value for match in matches)
            self.event_hub.publish(
                event_type="watchlist_hit",
                plate_text=plate.plate_text,
                country_code=plate.country_code,
                summary=f"ALARM ({cats}): {plate.plate_text}",
                severity="alert",
            )
            self.plugins.dispatch(
                "watchlist_hit",
                {
                    "plate_text": plate.plate_text,
                    "country_code": plate.country_code,
                    "categories": [match.entry.category.value for match in matches],
                    "route": route,
                },
            )
            if any(
                match.entry.category.value in ("blocklist", "stolen", "denylist")
                for match in matches
            ):
                self.notifications.dispatch_alert(
                    "watchlist_alert",
                    f"Watchlist Alert: {plate.plate_text}",
                    f"Plate {plate.plate_text} ({cats}) detected on {route}",
                )
            if self.webhook_dispatcher is None:
                continue
            event = WebhookAlertEvent(
                event_id=uuid.uuid4().hex,
                event_type=AlertEventType.WATCHLIST_HIT,
                timestamp_epoch_ms=int(time.time() * 1000),
                country_code=plate.country_code,
                plate_text=plate.plate_text,
                payload={
                    "route": route,
                    "confidence": plate.combined_confidence,
                    "categories": [match.entry.category.value for match in matches],
                    "matched_plates": [match.entry.plate_text for match in matches],
                },
            )
            self.webhook_dispatcher.dispatch(event)

    def capture_active_learning(
        self,
        raw_bytes: bytes,
        result: PipelineInferenceResult,
    ) -> None:
        if not result.plates:
            return
        sample_id = compute_payload_sha256(raw_bytes)[:16]
        self.active_learning_queue.enqueue_plates(sample_id, result.plates)

    def record_shadow_comparison(
        self,
        raw_bytes: bytes,
        result: PipelineInferenceResult,
    ) -> None:
        if self.shadow_runner is None:
            return
        sample_id = compute_payload_sha256(raw_bytes)[:16]
        self.shadow_runner.record_external_comparison(sample_id, result, raw_bytes)

    def decode_video_frames(
        self,
        frames: tuple[SinglePredictRequest, ...],
        fps: float,
    ) -> list[VideoFrameInput]:
        if len(frames) > self.config.max_batch_size:
            raise InvalidInputError(
                f"Video frame count {len(frames)} exceeds limit {self.config.max_batch_size}",
                details={
                    "frame_count": len(frames),
                    "max_batch_size": self.config.max_batch_size,
                },
            )
        frame_inputs: list[VideoFrameInput] = []
        for idx, frame_req in enumerate(frames):
            raw_bytes = decode_base64_payload(
                frame_req.image_base64,
                frame_req.mime_type,
                self.config,
            )
            frame_inputs.append(
                VideoFrameInput(
                    frame_index=idx,
                    timestamp_ms=round((idx * 1000.0) / fps, 4),
                    image_bytes=raw_bytes,
                    country_code=frame_req.country_code,
                )
            )
        return frame_inputs


__all__ = [
    "ServingState",
    "decode_base64_payload",
    "filter_video_frame_plates",
    "load_pipeline_from_config",
    "predict_bytes_with_optional_country",
]
