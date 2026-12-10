import base64
import binascii
import json
import os
import time
import uuid
from collections.abc import Mapping, MutableMapping
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from starlette.concurrency import run_in_threadpool

from plate_vision import __version__
from plate_vision.config.schema import ServingConfig
from plate_vision.data.active_learning import ActiveLearningQueue
from plate_vision.data.profiles import DEFAULT_PROFILE_REGISTRY, get_country_profile
from plate_vision.evaluation.monitoring import DriftDetector, DriftReport
from plate_vision.evaluation.shadow import ShadowEvaluationSummary, ShadowPipelineRunner
from plate_vision.export.runtime import OnnxDetectorRuntime, OnnxRecognizerRuntime
from plate_vision.pipeline.fast_alpr_backend import (
    DEFAULT_FAST_ALPR_DETECTOR_MODEL,
    DEFAULT_FAST_ALPR_OCR_MODEL,
    DEFAULT_FAST_ALPR_VIDEO_DETECTOR_MODEL,
    FastAlprConfig,
    FastAlprPipeline,
    is_fast_alpr_available,
)
from plate_vision.pipeline.postprocess import (
    MultiCountryPostProcessor,
    postprocess_plate_text,
)
from plate_vision.pipeline.privacy import RedactionConfig, redact_image_bytes
from plate_vision.pipeline.quality import ImageQualityReport, assess_image_bytes_quality
from plate_vision.pipeline.rectification import decode_image_to_grayscale
from plate_vision.pipeline.runner import (
    PipelineInferenceResult,
    PlatePipelineProtocol,
    PlatePredictionResult,
    PlateVisionPipeline,
)
from plate_vision.pipeline.watchlist import WatchlistEntry, WatchlistMatcher
from plate_vision.serving.metrics import MetricsSnapshot, PrometheusMetricsRegistry
from plate_vision.serving.schemas import (
    ActiveLearningClearResponse,
    ActiveLearningExportRequest,
    ActiveLearningExportResponse,
    ActiveLearningQueueResponse,
    AnnotatedPredictRequest,
    AnnotatedPredictResponse,
    AuditLogResponse,
    AuditPruneResponse,
    BatchPredictRequest,
    BatchPredictResponse,
    CacheClearResponse,
    CacheStatsResponse,
    CameraTamperAlertsResponse,
    CameraTamperCheckRequest,
    CorridorCheckpointEventRequest,
    CountryAutoDetectRequest,
    CountryProfilesResponse,
    DriftEvaluationRequest,
    EnforcementEvaluateRequest,
    EnforcementEvaluateResponse,
    EnforcementExemptRequest,
    EnforcementExemptResponse,
    EnforcementRuleRegisterRequest,
    EnforcementTicketsResponse,
    FleetCheckInRequest,
    FleetCheckOutRequest,
    HealthStatusResponse,
    ImageQualityAssessRequest,
    JourneyQueryRequest,
    LezInspectRequest,
    ParkingGateEventRequest,
    ParkingStatusResponse,
    PlateFormatValidateRequest,
    PlateFormatValidateResponse,
    PrivacyRedactRequest,
    PrivacyRedactResponse,
    ReadinessStatusResponse,
    ServiceInfoResponse,
    ShadowClearResponse,
    ShadowRecordsResponse,
    SinglePredictRequest,
    StructuredErrorResponse,
    TollAccountRegisterRequest,
    TollPassageRequest,
    TollTopUpRequest,
    VideoAnalyticsPredictRequest,
    VideoAnalyticsPredictResponse,
    VideoPredictRequest,
    WatchlistBulkCreateRequest,
    WatchlistCheckRequest,
    WatchlistCheckResponse,
    WatchlistEntriesResponse,
    WatchlistEntryCreateRequest,
    WatchlistRemoveResponse,
    WebhookDeliveriesResponse,
    WebhookReplayResponse,
    WebhookTestRequest,
)
from plate_vision.serving.security import (
    SlidingWindowRateLimiter,
    resolve_cors_origin,
    verify_api_key,
    verify_client_ip,
)
from plate_vision.serving.ui import render_scanner_html
from plate_vision.serving.webhooks import (
    AlertEventType,
    UrllibWebhookTransport,
    WebhookAlertDispatcher,
    WebhookAlertEvent,
    WebhookDeliveryRecord,
)
from plate_vision.utils.exceptions import (
    ConfigurationError,
    CorruptedImageError,
    EmptyDetectionError,
    InferenceTimeoutError,
    InvalidInputError,
    ModelLoadError,
    PlateVisionError,
)
from plate_vision.utils.storage import (
    AuditStorageSummary,
    InMemoryPredictionStore,
    LocalJsonlPredictionStore,
    PredictionStorageProtocol,
    SqlitePredictionStore,
    build_audit_record,
    compute_payload_sha256,
    format_audit_records_csv,
    search_audit_records,
    summarize_audit_records,
)
from plate_vision.video.analytics import CalibrationZone, VideoTrafficAnalyzer
from plate_vision.video.annotator import AnnotatedFrameConfig, annotate_frame_bytes
from plate_vision.video.corridor import (
    CorridorAnalyticsSummary,
    CorridorEntryObservation,
    CorridorPassageRecord,
    HighwayCorridorMonitor,
)
from plate_vision.video.enforcement import (
    EnforcementSummary,
    EnforcementZoneRule,
    TrafficEnforcementEngine,
    ViolationObservation,
)
from plate_vision.video.fleet import (
    FleetCheckInObservation,
    FleetOperationsSummary,
    FleetTerminalController,
    FleetTurnaroundRecord,
)
from plate_vision.video.journey import (
    CameraSighting,
    MultiCameraJourneyTracker,
    VehicleJourneyReport,
)
from plate_vision.video.lez import (
    LezEnforcementSummary,
    LezInspectionResult,
    LowEmissionZoneInspector,
)
from plate_vision.video.parking import GateAccessDecision, ParkingLotManager
from plate_vision.video.processor import (
    VideoFrameInput,
    VideoStreamProcessor,
    VideoStreamSummary,
)
from plate_vision.video.tamper import CameraTamperMonitor, FrameHealthAssessment
from plate_vision.video.toll import (
    TollAccount,
    TollCollectionSummary,
    TollGantryEngine,
    TollTransaction,
)


def map_error_to_status_code(exc: PlateVisionError) -> int:
    if isinstance(exc, InvalidInputError | CorruptedImageError):
        return 422
    if isinstance(exc, EmptyDetectionError):
        return 404
    if isinstance(exc, InferenceTimeoutError):
        return 504
    if isinstance(exc, ModelLoadError):
        return 503
    return 500


def _decode_base64_payload(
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


def _filter_video_frame_plates(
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


def load_pipeline_from_config(config: ServingConfig) -> PlatePipelineProtocol:
    if config.inference_backend == "fast_alpr":
        alpr_config = FastAlprConfig(
            detector_model=config.fast_alpr_detector_model,
            ocr_model=config.fast_alpr_ocr_model,
        )
        return FastAlprPipeline(
            config=alpr_config,
            max_payload_bytes=config.max_payload_bytes,
            timeout_seconds=max(config.timeout_seconds, 15.0),
        )
    detector = OnnxDetectorRuntime(config.detector_onnx_path)
    recognizer = OnnxRecognizerRuntime(config.recognizer_onnx_path)
    return PlateVisionPipeline(
        detector=detector,
        recognizer=recognizer,
        max_payload_bytes=config.max_payload_bytes,
        timeout_seconds=config.timeout_seconds,
    )


def _predict_bytes_with_optional_country(
    runner: PlatePipelineProtocol,
    raw_bytes: bytes,
    country_code: str | None,
) -> tuple[PipelineInferenceResult, bool]:
    hits_before = runner.cache.hits if runner.cache is not None else 0
    if isinstance(runner, FastAlprPipeline):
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


def _persist_audit_if_needed(
    *,
    runner: PlatePipelineProtocol,
    active_storage: PredictionStorageProtocol,
    raw_bytes: bytes,
    result: PipelineInferenceResult,
    country_code: str | None,
    cached: bool,
) -> None:
    if runner.storage is active_storage:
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
    active_storage.save(record)


def _dispatch_watchlist_webhooks(
    result: PipelineInferenceResult,
    *,
    watchlist: WatchlistMatcher,
    dispatcher: WebhookAlertDispatcher | None,
    route: str,
) -> None:
    if dispatcher is None:
        return
    for plate in result.plates:
        matches = watchlist.check(plate.plate_text, country_code=plate.country_code)
        if not matches:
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
        dispatcher.dispatch(event)


def _capture_active_learning(
    queue: ActiveLearningQueue,
    raw_bytes: bytes,
    result: PipelineInferenceResult,
) -> None:
    if not result.plates:
        return
    sample_id = compute_payload_sha256(raw_bytes)[:16]
    queue.enqueue_plates(sample_id, result.plates)


def _record_shadow_comparison(
    shadow_runner: ShadowPipelineRunner | None,
    raw_bytes: bytes,
    primary_result: PipelineInferenceResult,
) -> None:
    if shadow_runner is None:
        return
    sample_id = compute_payload_sha256(raw_bytes)[:16]
    shadow_runner.record_external_comparison(sample_id, primary_result, raw_bytes)


class SecurityAndAuditMiddleware:
    def __init__(
        self,
        app: Any,
        config: ServingConfig,
        metrics: PrometheusMetricsRegistry,
        rate_limiter: SlidingWindowRateLimiter,
    ) -> None:
        self.app = app
        self.config = config
        self.metrics = metrics
        self.rate_limiter = rate_limiter

    async def __call__(
        self,
        scope: MutableMapping[str, Any],
        receive: Any,
        send: Any,
    ) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        raw_headers: list[tuple[bytes, bytes]] = list(scope.get("headers", []))
        header_map: dict[str, str] = {
            bytes(k).decode("latin-1").lower(): bytes(v).decode("latin-1") for k, v in raw_headers
        }
        request_id = header_map.get("x-request-id", "").strip() or uuid.uuid4().hex
        path = str(scope.get("path", "/"))
        client_tuple = scope.get("client")
        client_host = (
            str(client_tuple[0])
            if isinstance(client_tuple, tuple | list) and client_tuple
            else "unknown"
        )
        provided_api_key = header_map.get("x-api-key")
        cors_origin = resolve_cors_origin(
            header_map.get("origin"),
            self.config.cors_allowed_origins,
        )
        cors_headers = self._cors_headers(cors_origin)
        method = str(scope.get("method", "GET")).upper()
        rate_remaining: int | None = None

        if method == "OPTIONS" and cors_origin is not None:
            await self._send_empty(
                send,
                status_code=204,
                extra_headers=[
                    (b"x-request-id", request_id.encode("latin-1")),
                    *cors_headers,
                    (b"access-control-allow-methods", b"GET, POST, DELETE, OPTIONS"),
                    (b"access-control-allow-headers", b"content-type, x-api-key, x-request-id"),
                ],
            )
            return

        if path not in ("/healthz", "/readyz"):
            if not verify_client_ip(client_host, self.config.allowed_client_ips):
                self.metrics.record_error("FORBIDDEN")
                self.metrics.record_request(route=path, status_code=403, latency_ms=0.0)
                err_body = StructuredErrorResponse(
                    error_code="FORBIDDEN",
                    message="Client IP is not allowed",
                    details={"request_id": request_id, "client_host": client_host},
                )
                await self._send_json(
                    send,
                    status_code=403,
                    payload=err_body.model_dump(),
                    extra_headers=[
                        (b"x-request-id", request_id.encode("latin-1")),
                        *cors_headers,
                    ],
                )
                return

            if not verify_api_key(provided_api_key, self.config.api_keys):
                self.metrics.record_error("UNAUTHORIZED")
                self.metrics.record_request(route=path, status_code=401, latency_ms=0.0)
                err_body = StructuredErrorResponse(
                    error_code="UNAUTHORIZED",
                    message="Missing or invalid API key",
                    details={"request_id": request_id},
                )
                await self._send_json(
                    send,
                    status_code=401,
                    payload=err_body.model_dump(),
                    extra_headers=[
                        (b"x-request-id", request_id.encode("latin-1")),
                        *cors_headers,
                    ],
                )
                return

            client_key = provided_api_key if provided_api_key else client_host
            decision = self.rate_limiter.check(client_key)
            rate_remaining = decision.remaining
            if not decision.allowed:
                self.metrics.record_error("RATE_LIMIT_EXCEEDED")
                self.metrics.record_request(route=path, status_code=429, latency_ms=0.0)
                err_body = StructuredErrorResponse(
                    error_code="RATE_LIMIT_EXCEEDED",
                    message="Rate limit exceeded",
                    details={
                        "request_id": request_id,
                        "reset_after_seconds": decision.reset_after_seconds,
                    },
                )
                await self._send_json(
                    send,
                    status_code=429,
                    payload=err_body.model_dump(),
                    extra_headers=[
                        (b"x-request-id", request_id.encode("latin-1")),
                        *cors_headers,
                        (b"x-ratelimit-remaining", b"0"),
                        (
                            b"retry-after",
                            str(max(1, int(decision.reset_after_seconds))).encode("ascii"),
                        ),
                    ],
                )
                return

        async def send_with_headers(message: MutableMapping[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                headers: list[tuple[bytes, bytes]] = list(message.get("headers", []))
                headers.append((b"x-request-id", request_id.encode("latin-1")))
                headers.extend(cors_headers)
                if rate_remaining is not None:
                    headers.append(
                        (
                            b"x-ratelimit-remaining",
                            str(rate_remaining).encode("ascii"),
                        )
                    )
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)

    @staticmethod
    def _cors_headers(cors_origin: str | None) -> list[tuple[bytes, bytes]]:
        if cors_origin is None:
            return []
        headers: list[tuple[bytes, bytes]] = [
            (b"access-control-allow-origin", cors_origin.encode("latin-1")),
        ]
        if cors_origin != "*":
            headers.append((b"vary", b"Origin"))
        return headers

    @staticmethod
    async def _send_empty(
        send: Any,
        status_code: int,
        extra_headers: list[tuple[bytes, bytes]],
    ) -> None:
        headers: list[tuple[bytes, bytes]] = [
            (b"content-length", b"0"),
            *extra_headers,
        ]
        await send(
            {
                "type": "http.response.start",
                "status": status_code,
                "headers": headers,
            }
        )
        await send(
            {
                "type": "http.response.body",
                "body": b"",
                "more_body": False,
            }
        )

    @staticmethod
    async def _send_json(
        send: Any,
        status_code: int,
        payload: dict[str, Any],
        extra_headers: list[tuple[bytes, bytes]],
    ) -> None:
        raw = json.dumps(payload).encode("utf-8")
        headers: list[tuple[bytes, bytes]] = [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(raw)).encode("ascii")),
            *extra_headers,
        ]
        await send(
            {
                "type": "http.response.start",
                "status": status_code,
                "headers": headers,
            }
        )
        await send(
            {
                "type": "http.response.body",
                "body": raw,
                "more_body": False,
            }
        )


def create_app(
    config: ServingConfig | None = None,
    pipeline: PlatePipelineProtocol | None = None,
    metrics: PrometheusMetricsRegistry | None = None,
    rate_limiter: SlidingWindowRateLimiter | None = None,
    storage: PredictionStorageProtocol | None = None,
    watchlist: WatchlistMatcher | None = None,
    drift_detector: DriftDetector | None = None,
    parking_manager: ParkingLotManager | None = None,
    corridor_monitor: HighwayCorridorMonitor | None = None,
    lez_inspector: LowEmissionZoneInspector | None = None,
    journey_tracker: MultiCameraJourneyTracker | None = None,
    tamper_monitor: CameraTamperMonitor | None = None,
    fleet_controller: FleetTerminalController | None = None,
    toll_engine: TollGantryEngine | None = None,
    enforcement_engine: TrafficEnforcementEngine | None = None,
    webhook_dispatcher: WebhookAlertDispatcher | None = None,
    active_learning_queue: ActiveLearningQueue | None = None,
    shadow_runner: ShadowPipelineRunner | None = None,
) -> FastAPI:
    if config is not None:
        active_config = config
    else:
        cfg_kwargs: dict[str, Any] = {}
        backend_env = os.environ.get("PLATE_VISION_INFERENCE_BACKEND", "").strip().lower()
        if backend_env == "fast_alpr":
            cfg_kwargs["inference_backend"] = "fast_alpr"
            det_env = os.environ.get("PLATE_VISION_FAST_ALPR_DETECTOR_MODEL", "").strip()
            ocr_env = os.environ.get("PLATE_VISION_FAST_ALPR_OCR_MODEL", "").strip()
            if det_env:
                cfg_kwargs["fast_alpr_detector_model"] = det_env
            if ocr_env:
                cfg_kwargs["fast_alpr_ocr_model"] = ocr_env
        sqlite_env = os.environ.get("PLATE_VISION_AUDIT_SQLITE_PATH", "").strip()
        if sqlite_env:
            cfg_kwargs["audit_sqlite_path"] = Path(sqlite_env)
        wl_env = os.environ.get("PLATE_VISION_WATCHLIST_PATH", "").strip()
        if wl_env:
            cfg_kwargs["watchlist_json_path"] = Path(wl_env)
        wh_url_env = os.environ.get("PLATE_VISION_WEBHOOK_URL", "").strip()
        wh_secret_env = os.environ.get("PLATE_VISION_WEBHOOK_SECRET", "").strip()
        if wh_url_env:
            cfg_kwargs["webhook_endpoint_url"] = wh_url_env
        if wh_secret_env:
            cfg_kwargs["webhook_signing_secret"] = wh_secret_env
        cors_env = os.environ.get("PLATE_VISION_CORS_ORIGINS", "").strip()
        if cors_env:
            cfg_kwargs["cors_allowed_origins"] = tuple(
                item.strip() for item in cors_env.split(",") if item.strip()
            )
        ips_env = os.environ.get("PLATE_VISION_ALLOWED_CLIENT_IPS", "").strip()
        if ips_env:
            cfg_kwargs["allowed_client_ips"] = tuple(
                item.strip() for item in ips_env.split(",") if item.strip()
            )
        rpm_env = os.environ.get("PLATE_VISION_RATE_LIMIT_RPM", "").strip()
        if rpm_env.isdigit() and int(rpm_env) > 0:
            cfg_kwargs["rate_limit_requests_per_minute"] = int(rpm_env)
        else:
            cfg_kwargs["rate_limit_requests_per_minute"] = 3600
        active_config = ServingConfig(**cfg_kwargs)
    active_metrics = metrics if metrics is not None else PrometheusMetricsRegistry()
    active_limiter = (
        rate_limiter
        if rate_limiter is not None
        else SlidingWindowRateLimiter(
            max_requests_per_window=active_config.rate_limit_requests_per_minute,
            window_seconds=60.0,
        )
    )
    active_storage: PredictionStorageProtocol
    if storage is not None:
        active_storage = storage
    elif pipeline is not None and pipeline.storage is not None:
        active_storage = pipeline.storage
    elif active_config.audit_sqlite_path is not None:
        active_storage = SqlitePredictionStore(active_config.audit_sqlite_path)
    else:
        active_storage = InMemoryPredictionStore()
    active_watchlist: WatchlistMatcher
    if watchlist is not None:
        active_watchlist = watchlist
    elif active_config.watchlist_json_path is not None:
        active_watchlist = WatchlistMatcher.from_json(active_config.watchlist_json_path)
    else:
        active_watchlist = WatchlistMatcher()
    active_parking = (
        parking_manager
        if parking_manager is not None
        else ParkingLotManager(watchlist=active_watchlist)
    )
    active_corridor = corridor_monitor if corridor_monitor is not None else HighwayCorridorMonitor()
    active_lez = lez_inspector if lez_inspector is not None else LowEmissionZoneInspector()
    active_journey = journey_tracker if journey_tracker is not None else MultiCameraJourneyTracker()
    active_tamper = tamper_monitor if tamper_monitor is not None else CameraTamperMonitor()
    active_fleet = fleet_controller if fleet_controller is not None else FleetTerminalController()
    active_toll = toll_engine if toll_engine is not None else TollGantryEngine()
    active_enforcement = (
        enforcement_engine if enforcement_engine is not None else TrafficEnforcementEngine()
    )
    active_webhook_dispatcher: WebhookAlertDispatcher | None
    if webhook_dispatcher is not None:
        active_webhook_dispatcher = webhook_dispatcher
    elif (
        active_config.webhook_endpoint_url is not None
        and active_config.webhook_signing_secret is not None
    ):
        active_webhook_dispatcher = WebhookAlertDispatcher(
            active_config.webhook_endpoint_url,
            active_config.webhook_signing_secret,
            transport=UrllibWebhookTransport(timeout_seconds=active_config.webhook_timeout_seconds),
            max_retries=active_config.webhook_max_retries,
        )
    else:
        active_webhook_dispatcher = None
    active_al_queue = (
        active_learning_queue if active_learning_queue is not None else ActiveLearningQueue()
    )
    active_pipeline = pipeline
    active_fast_video_pipeline: PlatePipelineProtocol | None = None

    app = FastAPI(
        title="Plate-Vision Inference Service",
        version=__version__,
    )
    app.add_middleware(
        SecurityAndAuditMiddleware,
        config=active_config,
        metrics=active_metrics,
        rate_limiter=active_limiter,
    )

    @app.exception_handler(PlateVisionError)
    async def handle_domain_error(
        request: Request,
        exc: PlateVisionError,
    ) -> JSONResponse:
        status_code = map_error_to_status_code(exc)
        active_metrics.record_error(exc.error_code)
        active_metrics.record_request(
            route=request.url.path,
            status_code=status_code,
            latency_ms=0.0,
        )
        body = StructuredErrorResponse(
            error_code=exc.error_code,
            message=exc.message,
            details=dict(exc.details),
        )
        return JSONResponse(status_code=status_code, content=body.model_dump())

    def _resolve_pipeline() -> PlatePipelineProtocol:
        nonlocal active_pipeline
        if active_pipeline is not None:
            return active_pipeline
        active_pipeline = load_pipeline_from_config(active_config)
        return active_pipeline

    def _resolve_video_frame_pipeline(*, fast_mode: bool) -> PlatePipelineProtocol:
        nonlocal active_fast_video_pipeline
        if not fast_mode or pipeline is not None or active_config.inference_backend != "fast_alpr":
            return _resolve_pipeline()
        if active_fast_video_pipeline is None:
            fast_cfg = FastAlprConfig(
                detector_model=DEFAULT_FAST_ALPR_VIDEO_DETECTOR_MODEL,
                ocr_model=active_config.fast_alpr_ocr_model or DEFAULT_FAST_ALPR_OCR_MODEL,
                detector_conf_thresh=0.35,
                onnx_num_threads=6,
            )
            active_fast_video_pipeline = FastAlprPipeline(
                config=fast_cfg,
                max_payload_bytes=active_config.max_payload_bytes,
                timeout_seconds=max(active_config.timeout_seconds, 15.0),
            )
        return active_fast_video_pipeline

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    async def scanner_ui() -> HTMLResponse:
        active_metrics.record_request("/", 200, 0.1)
        html_content = render_scanner_html(
            title="Plate-Vision Scanner",
            version=__version__,
            country_codes=DEFAULT_PROFILE_REGISTRY.available_codes(),
        )
        return HTMLResponse(
            content=html_content,
            status_code=200,
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate",
                "Pragma": "no-cache",
            },
        )

    @app.get("/healthz", response_model=HealthStatusResponse)
    async def healthz() -> HealthStatusResponse:
        active_metrics.record_request("/healthz", 200, 0.1)
        return HealthStatusResponse(
            status="ok",
            service="plate-vision",
            version=__version__,
        )

    @app.get("/v1/info", response_model=ServiceInfoResponse)
    async def service_info() -> ServiceInfoResponse:
        if isinstance(active_storage, SqlitePredictionStore):
            storage_backend = "sqlite"
        elif isinstance(active_storage, LocalJsonlPredictionStore):
            storage_backend = "jsonl"
        elif isinstance(active_storage, InMemoryPredictionStore):
            storage_backend = "memory"
        else:
            storage_backend = "custom"
        if active_config.inference_backend == "fast_alpr":
            detector_model = (
                active_config.fast_alpr_detector_model or DEFAULT_FAST_ALPR_DETECTOR_MODEL
            )
            ocr_model = active_config.fast_alpr_ocr_model or DEFAULT_FAST_ALPR_OCR_MODEL
        else:
            detector_model = str(active_config.detector_onnx_path)
            ocr_model = str(active_config.recognizer_onnx_path)
        active_metrics.record_request("/v1/info", 200, 0.1)
        return ServiceInfoResponse(
            service="plate-vision",
            version=__version__,
            inference_backend=active_config.inference_backend,
            detector_model=detector_model,
            ocr_model=ocr_model,
            audit_storage_backend=storage_backend,
            watchlist_persistent=(active_watchlist.storage_path is not None),
            webhook_configured=(active_webhook_dispatcher is not None),
            registered_countries_count=len(DEFAULT_PROFILE_REGISTRY.available_codes()),
        )

    @app.get("/readyz", response_model=ReadinessStatusResponse)
    async def readyz(response: Response) -> ReadinessStatusResponse:
        if active_pipeline is not None:
            active_metrics.record_request("/readyz", 200, 0.1)
            return ReadinessStatusResponse(
                ready=True,
                detector_loaded=True,
                recognizer_loaded=True,
            )
        if active_config.inference_backend == "fast_alpr":
            available = is_fast_alpr_available()
            status_code = 200 if available else 503
            response.status_code = status_code
            active_metrics.record_request("/readyz", status_code, 0.1)
            return ReadinessStatusResponse(
                ready=available,
                detector_loaded=available,
                recognizer_loaded=available,
            )
        det_ok = active_config.detector_onnx_path.is_file()
        rec_ok = active_config.recognizer_onnx_path.is_file()
        ready = det_ok and rec_ok
        status_code = 200 if ready else 503
        response.status_code = status_code
        active_metrics.record_request("/readyz", status_code, 0.1)
        return ReadinessStatusResponse(
            ready=ready,
            detector_loaded=det_ok,
            recognizer_loaded=rec_ok,
        )

    @app.get("/metrics")
    async def prometheus_metrics() -> PlainTextResponse:
        if not active_config.enable_metrics:
            return PlainTextResponse("metrics_disabled\n", status_code=404)
        return PlainTextResponse(
            active_metrics.render_prometheus_text(),
            media_type="text/plain; version=0.0.4",
        )

    @app.post("/v1/predict", response_model=PipelineInferenceResult)
    async def predict_single_json(
        payload: SinglePredictRequest,
    ) -> PipelineInferenceResult:
        raw_bytes = _decode_base64_payload(
            payload.image_base64,
            payload.mime_type,
            active_config,
        )
        runner = _resolve_pipeline()
        result, cached = _predict_bytes_with_optional_country(
            runner,
            raw_bytes,
            payload.country_code,
        )
        _persist_audit_if_needed(
            runner=runner,
            active_storage=active_storage,
            raw_bytes=raw_bytes,
            result=result,
            country_code=payload.country_code,
            cached=cached,
        )
        _dispatch_watchlist_webhooks(
            result,
            watchlist=active_watchlist,
            dispatcher=active_webhook_dispatcher,
            route="/v1/predict",
        )
        _capture_active_learning(active_al_queue, raw_bytes, result)
        _record_shadow_comparison(shadow_runner, raw_bytes, result)
        active_metrics.record_request(
            route="/v1/predict",
            status_code=200,
            latency_ms=result.latency_ms,
            plates_detected=len(result.plates),
        )
        return result

    @app.post("/v1/predict/frame", response_model=PipelineInferenceResult)
    async def predict_video_frame(
        request: Request,
        country_code: str | None = None,
        fast_mode: bool = True,
        min_confidence: float = 0.45,
        min_detector_confidence: float = 0.38,
        min_plate_width: float = 28.0,
        min_plate_height: float = 10.0,
        min_plate_length: int = 5,
    ) -> PipelineInferenceResult:
        if not 0.0 <= min_confidence <= 1.0:
            raise InvalidInputError(
                "min_confidence must be in [0.0, 1.0]",
                details={"min_confidence": min_confidence},
            )
        if not 0.0 <= min_detector_confidence <= 1.0:
            raise InvalidInputError(
                "min_detector_confidence must be in [0.0, 1.0]",
                details={"min_detector_confidence": min_detector_confidence},
            )
        if min_plate_width < 0.0 or min_plate_height < 0.0:
            raise InvalidInputError(
                "min_plate_width and min_plate_height must be >= 0.0",
                details={
                    "min_plate_width": min_plate_width,
                    "min_plate_height": min_plate_height,
                },
            )
        if min_plate_length < 1:
            raise InvalidInputError(
                "min_plate_length must be >= 1",
                details={"min_plate_length": min_plate_length},
            )
        raw_bytes = await request.body()
        if not raw_bytes:
            raise InvalidInputError("Frame payload must not be empty")
        if len(raw_bytes) > active_config.max_payload_bytes:
            raise InvalidInputError(
                f"Payload size {len(raw_bytes)} exceeds limit {active_config.max_payload_bytes}",
                details={
                    "payload_bytes": len(raw_bytes),
                    "max_payload_bytes": active_config.max_payload_bytes,
                },
            )
        runner = _resolve_video_frame_pipeline(fast_mode=fast_mode)
        raw_result, _ = await run_in_threadpool(
            _predict_bytes_with_optional_country,
            runner,
            raw_bytes,
            country_code,
        )
        filtered_plates = _filter_video_frame_plates(
            raw_result.plates,
            image_width=raw_result.image_width,
            image_height=raw_result.image_height,
            min_confidence=min_confidence,
            min_detector_confidence=min_detector_confidence,
            min_plate_width=min_plate_width,
            min_plate_height=min_plate_height,
            min_plate_length=min_plate_length,
        )
        filtered_result = PipelineInferenceResult(
            plates=filtered_plates,
            image_width=raw_result.image_width,
            image_height=raw_result.image_height,
            latency_ms=raw_result.latency_ms,
        )
        active_metrics.record_request(
            route="/v1/predict/frame",
            status_code=200,
            latency_ms=filtered_result.latency_ms,
            plates_detected=len(filtered_result.plates),
        )
        return filtered_result

    @app.post("/v1/predict/annotated", response_model=AnnotatedPredictResponse)
    async def predict_annotated_json(
        payload: AnnotatedPredictRequest,
    ) -> AnnotatedPredictResponse:
        start = time.perf_counter()
        raw_bytes = _decode_base64_payload(
            payload.image_base64,
            payload.mime_type,
            active_config,
        )
        runner = _resolve_pipeline()
        result, cached = _predict_bytes_with_optional_country(
            runner,
            raw_bytes,
            payload.country_code,
        )
        _persist_audit_if_needed(
            runner=runner,
            active_storage=active_storage,
            raw_bytes=raw_bytes,
            result=result,
            country_code=payload.country_code,
            cached=cached,
        )
        _dispatch_watchlist_webhooks(
            result,
            watchlist=active_watchlist,
            dispatcher=active_webhook_dispatcher,
            route="/v1/predict/annotated",
        )
        _capture_active_learning(active_al_queue, raw_bytes, result)
        annotated_png = annotate_frame_bytes(
            raw_bytes,
            result.plates,
            config=AnnotatedFrameConfig(
                line_thickness=payload.line_thickness,
                draw_label=payload.draw_label,
            ),
        )
        encoded = base64.b64encode(annotated_png).decode("ascii")
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request(
            route="/v1/predict/annotated",
            status_code=200,
            latency_ms=elapsed_ms,
            plates_detected=len(result.plates),
        )
        return AnnotatedPredictResponse(
            annotated_image_base64=encoded,
            mime_type="image/png",
            plates=result.plates,
            latency_ms=round(elapsed_ms, 4),
        )

    @app.post("/v1/quality/assess", response_model=ImageQualityReport)
    async def assess_quality_endpoint(
        payload: ImageQualityAssessRequest,
    ) -> ImageQualityReport:
        start = time.perf_counter()
        raw_bytes = _decode_base64_payload(
            payload.image_base64,
            payload.mime_type,
            active_config,
        )
        report = assess_image_bytes_quality(raw_bytes, thresholds=payload.thresholds)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request(
            route="/v1/quality/assess",
            status_code=200,
            latency_ms=elapsed_ms,
        )
        return report

    @app.post("/v1/privacy/redact", response_model=PrivacyRedactResponse)
    async def redact_plate_privacy(
        payload: PrivacyRedactRequest,
    ) -> PrivacyRedactResponse:
        start = time.perf_counter()
        raw_bytes = _decode_base64_payload(
            payload.image_base64,
            payload.mime_type,
            active_config,
        )
        runner = _resolve_pipeline()
        result, cached = _predict_bytes_with_optional_country(
            runner,
            raw_bytes,
            payload.country_code,
        )
        _persist_audit_if_needed(
            runner=runner,
            active_storage=active_storage,
            raw_bytes=raw_bytes,
            result=result,
            country_code=payload.country_code,
            cached=cached,
        )
        _dispatch_watchlist_webhooks(
            result,
            watchlist=active_watchlist,
            dispatcher=active_webhook_dispatcher,
            route="/v1/privacy/redact",
        )
        _capture_active_learning(active_al_queue, raw_bytes, result)
        redacted_png = redact_image_bytes(
            raw_bytes,
            [plate.bbox for plate in result.plates],
            config=RedactionConfig(
                mode=payload.mode,
                block_size=payload.block_size,
                fill_value=payload.fill_value,
            ),
        )
        encoded = base64.b64encode(redacted_png).decode("ascii")
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request(
            route="/v1/privacy/redact",
            status_code=200,
            latency_ms=elapsed_ms,
            plates_detected=len(result.plates),
        )
        return PrivacyRedactResponse(
            redacted_image_base64=encoded,
            mime_type="image/png",
            redacted_count=len(result.plates),
            mode=payload.mode,
            plates=result.plates,
            latency_ms=round(elapsed_ms, 4),
        )

    @app.post("/v1/predict/upload", response_model=PipelineInferenceResult)
    async def predict_single_upload(
        request: Request,
    ) -> PipelineInferenceResult:
        raw_ct = request.headers.get("content-type", "application/octet-stream")
        content_type = raw_ct.split(";")[0].strip().lower()
        if content_type not in active_config.allowed_mime_types:
            raise InvalidInputError(
                f"Unsupported upload MIME type: {content_type}",
                details={
                    "mime_type": content_type,
                    "allowed_mime_types": list(active_config.allowed_mime_types),
                },
            )
        raw_bytes = await request.body()
        if not raw_bytes:
            raise InvalidInputError("Uploaded file is empty")
        if len(raw_bytes) > active_config.max_payload_bytes:
            raise InvalidInputError(
                f"Uploaded file size {len(raw_bytes)} exceeds limit "
                f"{active_config.max_payload_bytes}",
                details={
                    "payload_bytes": len(raw_bytes),
                    "max_payload_bytes": active_config.max_payload_bytes,
                },
            )
        runner = _resolve_pipeline()
        result, cached = _predict_bytes_with_optional_country(
            runner,
            raw_bytes,
            None,
        )
        _persist_audit_if_needed(
            runner=runner,
            active_storage=active_storage,
            raw_bytes=raw_bytes,
            result=result,
            country_code=None,
            cached=cached,
        )
        _dispatch_watchlist_webhooks(
            result,
            watchlist=active_watchlist,
            dispatcher=active_webhook_dispatcher,
            route="/v1/predict/upload",
        )
        _capture_active_learning(active_al_queue, raw_bytes, result)
        _record_shadow_comparison(shadow_runner, raw_bytes, result)
        active_metrics.record_request(
            route="/v1/predict/upload",
            status_code=200,
            latency_ms=result.latency_ms,
            plates_detected=len(result.plates),
        )
        return result

    @app.post("/v1/predict/batch", response_model=BatchPredictResponse)
    async def predict_batch(
        payload: BatchPredictRequest,
    ) -> BatchPredictResponse:
        if len(payload.items) > active_config.max_batch_size:
            raise InvalidInputError(
                f"Batch size {len(payload.items)} exceeds limit {active_config.max_batch_size}",
                details={
                    "batch_size": len(payload.items),
                    "max_batch_size": active_config.max_batch_size,
                },
            )
        start = time.perf_counter()
        runner = _resolve_pipeline()
        results: list[PipelineInferenceResult] = []
        total_plates = 0

        for item in payload.items:
            raw_bytes = _decode_base64_payload(
                item.image_base64,
                item.mime_type,
                active_config,
            )
            res, cached = _predict_bytes_with_optional_country(
                runner,
                raw_bytes,
                item.country_code,
            )
            _persist_audit_if_needed(
                runner=runner,
                active_storage=active_storage,
                raw_bytes=raw_bytes,
                result=res,
                country_code=item.country_code,
                cached=cached,
            )
            _dispatch_watchlist_webhooks(
                res,
                watchlist=active_watchlist,
                dispatcher=active_webhook_dispatcher,
                route="/v1/predict/batch",
            )
            _capture_active_learning(active_al_queue, raw_bytes, res)
            results.append(res)
            total_plates += len(res.plates)

        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request(
            route="/v1/predict/batch",
            status_code=200,
            latency_ms=elapsed_ms,
            plates_detected=total_plates,
        )
        return BatchPredictResponse(
            results=tuple(results),
            total_plates=total_plates,
            batch_latency_ms=round(elapsed_ms, 4),
        )

    def _decode_video_frames(
        frames: tuple[SinglePredictRequest, ...],
        fps: float,
    ) -> list[VideoFrameInput]:
        if len(frames) > active_config.max_batch_size:
            raise InvalidInputError(
                f"Video frame count {len(frames)} exceeds limit {active_config.max_batch_size}",
                details={
                    "frame_count": len(frames),
                    "max_batch_size": active_config.max_batch_size,
                },
            )
        frame_inputs: list[VideoFrameInput] = []
        for idx, frame_req in enumerate(frames):
            raw_bytes = _decode_base64_payload(
                frame_req.image_base64,
                frame_req.mime_type,
                active_config,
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

    @app.post("/v1/predict/video", response_model=VideoStreamSummary)
    async def predict_video(
        payload: VideoPredictRequest,
    ) -> VideoStreamSummary:
        frame_inputs = _decode_video_frames(payload.frames, payload.fps)
        start = time.perf_counter()
        runner = _resolve_pipeline()
        processor = VideoStreamProcessor(pipeline=runner)
        summary = processor.process_stream(frame_inputs)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request(
            route="/v1/predict/video",
            status_code=200,
            latency_ms=elapsed_ms,
            plates_detected=summary.unique_tracks,
        )
        return summary

    @app.post("/v1/predict/video/analytics", response_model=VideoAnalyticsPredictResponse)
    async def predict_video_analytics(
        payload: VideoAnalyticsPredictRequest,
    ) -> VideoAnalyticsPredictResponse:
        frame_inputs = _decode_video_frames(payload.frames, payload.fps)
        start = time.perf_counter()
        runner = _resolve_pipeline()
        summary = VideoStreamProcessor(pipeline=runner).process_stream(frame_inputs)
        analyzer = VideoTrafficAnalyzer(
            zone=CalibrationZone(
                pixels_per_meter=payload.pixels_per_meter,
                speed_limit_kmh=payload.speed_limit_kmh,
            )
        )
        report = analyzer.analyze(summary)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request(
            route="/v1/predict/video/analytics",
            status_code=200,
            latency_ms=elapsed_ms,
            plates_detected=report.total_vehicles,
        )
        return VideoAnalyticsPredictResponse(
            stream_summary=summary,
            analytics=report,
        )

    @app.get("/v1/audit/recent", response_model=AuditLogResponse)
    async def audit_recent(limit: int = 50) -> AuditLogResponse:
        if limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        records = active_storage.list_records(limit=limit)
        active_metrics.record_request("/v1/audit/recent", 200, 0.1)
        return AuditLogResponse(records=records, count=len(records))

    @app.get("/v1/audit/search", response_model=AuditLogResponse)
    async def audit_search(
        plate: str = "",
        country_code: str | None = None,
        limit: int = 50,
    ) -> AuditLogResponse:
        if limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        if isinstance(
            active_storage,
            InMemoryPredictionStore | LocalJsonlPredictionStore | SqlitePredictionStore,
        ):
            matched = active_storage.search_by_plate(
                plate,
                country_code=country_code,
                limit=limit,
            )
        else:
            matched = search_audit_records(
                active_storage.list_records(),
                plate,
                country_code=country_code,
                limit=limit,
            )
        active_metrics.record_request("/v1/audit/search", 200, 0.1)
        return AuditLogResponse(records=matched, count=len(matched))

    @app.get("/v1/audit/summary", response_model=AuditStorageSummary)
    async def audit_summary() -> AuditStorageSummary:
        summary = summarize_audit_records(active_storage.list_records())
        active_metrics.record_request("/v1/audit/summary", 200, 0.1)
        return summary

    @app.get("/v1/audit/export.csv")
    async def audit_export_csv(
        limit: int = 500,
        country_code: str | None = None,
    ) -> PlainTextResponse:
        if limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        if country_code is not None and country_code.strip():
            records = search_audit_records(
                active_storage.list_records(),
                "",
                country_code=country_code,
                limit=limit,
            )
        else:
            records = active_storage.list_records(limit=limit)
        csv_body = format_audit_records_csv(records)
        active_metrics.record_request("/v1/audit/export.csv", 200, 0.1)
        return PlainTextResponse(
            content=csv_body,
            status_code=200,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="plate_audit_export.csv"'},
        )

    @app.delete("/v1/audit/prune", response_model=AuditPruneResponse)
    async def audit_prune(older_than_epoch_ms: int) -> AuditPruneResponse:
        if older_than_epoch_ms < 0:
            raise InvalidInputError(
                "older_than_epoch_ms must be non-negative",
                details={"older_than_epoch_ms": older_than_epoch_ms},
            )
        if not isinstance(
            active_storage,
            InMemoryPredictionStore | LocalJsonlPredictionStore | SqlitePredictionStore,
        ):
            raise InvalidInputError(
                "Configured audit storage does not support retention pruning",
                details={"storage_type": type(active_storage).__name__},
            )
        deleted_count = active_storage.prune_older_than(older_than_epoch_ms)
        remaining_count = len(active_storage.list_records())
        active_metrics.record_request("/v1/audit/prune", 200, 0.1)
        return AuditPruneResponse(
            deleted_count=deleted_count,
            remaining_count=remaining_count,
            cutoff_epoch_ms=older_than_epoch_ms,
        )

    @app.post("/v1/watchlist/check", response_model=WatchlistCheckResponse)
    async def check_watchlist(
        payload: WatchlistCheckRequest,
    ) -> WatchlistCheckResponse:
        matches = active_watchlist.check(
            payload.plate_text,
            country_code=payload.country_code,
        )
        active_metrics.record_request("/v1/watchlist/check", 200, 0.1)
        return WatchlistCheckResponse(matches=matches, matched=bool(matches))

    @app.post("/v1/watchlist/entry", response_model=WatchlistEntry)
    async def add_watchlist_entry(
        payload: WatchlistEntryCreateRequest,
    ) -> WatchlistEntry:
        entry = WatchlistEntry(
            plate_text=payload.plate_text,
            country_code=payload.country_code,
            category=payload.category,
            note=payload.note,
        )
        added = active_watchlist.add_entry(entry)
        active_metrics.record_request("/v1/watchlist/entry", 200, 0.1)
        return added

    @app.get("/v1/watchlist/entries", response_model=WatchlistEntriesResponse)
    async def list_watchlist_entries() -> WatchlistEntriesResponse:
        entries = active_watchlist.list_entries()
        active_metrics.record_request("/v1/watchlist/entries", 200, 0.1)
        return WatchlistEntriesResponse(entries=entries, count=len(entries))

    @app.delete("/v1/watchlist/entry", response_model=WatchlistRemoveResponse)
    async def remove_watchlist_entry(
        plate_text: str,
        country_code: str = "TR",
    ) -> WatchlistRemoveResponse:
        removed = active_watchlist.remove_entry(plate_text, country_code=country_code)
        remaining = len(active_watchlist.list_entries())
        active_metrics.record_request("/v1/watchlist/entry", 200, 0.1)
        return WatchlistRemoveResponse(removed=removed, remaining_count=remaining)

    @app.post("/v1/watchlist/bulk", response_model=WatchlistEntriesResponse)
    async def bulk_add_watchlist_entries(
        payload: WatchlistBulkCreateRequest,
    ) -> WatchlistEntriesResponse:
        new_entries = [
            WatchlistEntry(
                plate_text=item.plate_text,
                country_code=item.country_code,
                category=item.category,
                note=item.note,
            )
            for item in payload.entries
        ]
        active_watchlist.bulk_add_entries(new_entries)
        entries = active_watchlist.list_entries()
        active_metrics.record_request("/v1/watchlist/bulk", 200, 0.1)
        return WatchlistEntriesResponse(entries=entries, count=len(entries))

    @app.get("/v1/profiles", response_model=CountryProfilesResponse)
    async def list_country_profiles() -> CountryProfilesResponse:
        codes = DEFAULT_PROFILE_REGISTRY.available_codes()
        active_metrics.record_request("/v1/profiles", 200, 0.1)
        return CountryProfilesResponse(country_codes=codes, count=len(codes))

    @app.post("/v1/profiles/validate", response_model=PlateFormatValidateResponse)
    async def validate_plate_format(
        payload: PlateFormatValidateRequest,
    ) -> PlateFormatValidateResponse:
        try:
            checked = postprocess_plate_text(
                payload.plate_text,
                country_code=payload.country_code,
            )
        except ConfigurationError as exc:
            raise InvalidInputError(exc.message, details=exc.details) from exc
        active_metrics.record_request("/v1/profiles/validate", 200, 0.1)
        return PlateFormatValidateResponse(
            country_code=checked.country_code,
            raw_text=checked.raw_text,
            normalized_text=checked.normalized_text,
            corrected_text=checked.corrected_text,
            is_valid_format=checked.is_valid_format,
            was_corrected=checked.was_corrected,
        )

    @app.post("/v1/profiles/detect", response_model=PlateFormatValidateResponse)
    async def detect_plate_country(
        payload: CountryAutoDetectRequest,
    ) -> PlateFormatValidateResponse:
        candidates = (
            payload.candidate_countries
            if payload.candidate_countries is not None
            else DEFAULT_PROFILE_REGISTRY.available_codes()
        )
        try:
            processor = MultiCountryPostProcessor(country_codes=candidates)
        except ConfigurationError as exc:
            raise InvalidInputError(exc.message, details=exc.details) from exc
        resolved = processor.resolve(payload.plate_text)
        active_metrics.record_request("/v1/profiles/detect", 200, 0.1)
        return PlateFormatValidateResponse(
            country_code=resolved.country_code,
            raw_text=resolved.raw_text,
            normalized_text=resolved.normalized_text,
            corrected_text=resolved.corrected_text,
            is_valid_format=resolved.is_valid_format,
            was_corrected=resolved.was_corrected,
        )

    @app.get("/v1/webhooks/deliveries", response_model=WebhookDeliveriesResponse)
    async def list_webhook_deliveries(limit: int = 50) -> WebhookDeliveriesResponse:
        if limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        if active_webhook_dispatcher is None:
            active_metrics.record_request("/v1/webhooks/deliveries", 200, 0.1)
            return WebhookDeliveriesResponse(
                deliveries=(),
                count=0,
                total_dispatched=0,
                delivered_count=0,
                dead_letter_count=0,
            )
        deliveries = active_webhook_dispatcher.list_deliveries(limit=limit)
        history = active_webhook_dispatcher.delivery_history
        delivered_count = sum(1 for item in history if item.delivered)
        active_metrics.record_request("/v1/webhooks/deliveries", 200, 0.1)
        return WebhookDeliveriesResponse(
            deliveries=deliveries,
            count=len(deliveries),
            total_dispatched=len(history),
            delivered_count=delivered_count,
            dead_letter_count=len(active_webhook_dispatcher.dead_letter_queue),
        )

    @app.post("/v1/webhooks/test", response_model=WebhookDeliveryRecord)
    async def send_test_webhook(payload: WebhookTestRequest) -> WebhookDeliveryRecord:
        if active_webhook_dispatcher is None:
            raise ModelLoadError(
                "Webhook dispatcher is not configured",
                details={"endpoint": "/v1/webhooks/test"},
            )
        event = WebhookAlertEvent(
            event_id=uuid.uuid4().hex,
            event_type=payload.event_type,
            timestamp_epoch_ms=int(time.time() * 1000),
            country_code=payload.country_code,
            plate_text=payload.plate_text,
            payload={"route": "/v1/webhooks/test", "note": payload.note},
        )
        record = active_webhook_dispatcher.dispatch(event)
        active_metrics.record_request("/v1/webhooks/test", 200, 0.1)
        return record

    @app.post("/v1/webhooks/replay", response_model=WebhookReplayResponse)
    async def replay_webhook_dead_letters() -> WebhookReplayResponse:
        if active_webhook_dispatcher is None:
            raise ModelLoadError(
                "Webhook dispatcher is not configured",
                details={"endpoint": "/v1/webhooks/replay"},
            )
        records = active_webhook_dispatcher.replay_dead_letters()
        succeeded_count = sum(1 for item in records if item.delivered)
        active_metrics.record_request("/v1/webhooks/replay", 200, 0.1)
        return WebhookReplayResponse(
            replayed_count=len(records),
            succeeded_count=succeeded_count,
            remaining_dead_letters=len(active_webhook_dispatcher.dead_letter_queue),
            deliveries=records,
        )

    @app.post("/v1/monitoring/drift", response_model=DriftReport)
    async def evaluate_drift(
        payload: DriftEvaluationRequest,
    ) -> DriftReport:
        if drift_detector is None:
            raise ModelLoadError("Drift detector baseline is not configured")
        report = drift_detector.evaluate(
            current_brightness=payload.brightness,
            current_contrast=payload.contrast,
            current_confidences=payload.confidences,
        )
        active_metrics.record_request("/v1/monitoring/drift", 200, 0.1)
        return report

    @app.post("/v1/parking/entry", response_model=GateAccessDecision)
    async def parking_entry(
        payload: ParkingGateEventRequest,
    ) -> GateAccessDecision:
        start = time.perf_counter()
        decision = active_parking.record_entry(
            payload.plate_text,
            country_code=payload.country_code,
            timestamp_ms=payload.timestamp_ms,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/parking/entry", 200, elapsed_ms)
        return decision

    @app.post("/v1/parking/exit", response_model=GateAccessDecision)
    async def parking_exit(
        payload: ParkingGateEventRequest,
    ) -> GateAccessDecision:
        start = time.perf_counter()
        decision = active_parking.record_exit(
            payload.plate_text,
            country_code=payload.country_code,
            timestamp_ms=payload.timestamp_ms,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/parking/exit", 200, elapsed_ms)
        return decision

    @app.get("/v1/parking/status", response_model=ParkingStatusResponse)
    async def parking_status() -> ParkingStatusResponse:
        status = ParkingStatusResponse(
            occupancy_count=active_parking.occupancy_count,
            capacity=active_parking.capacity,
            total_revenue=active_parking.total_revenue(),
            active_sessions=active_parking.active_sessions(),
            closed_sessions=active_parking.closed_sessions(),
        )
        active_metrics.record_request("/v1/parking/status", 200, 0.1)
        return status

    @app.post("/v1/corridor/entry", response_model=CorridorEntryObservation)
    async def corridor_entry(
        payload: CorridorCheckpointEventRequest,
    ) -> CorridorEntryObservation:
        start = time.perf_counter()
        observation = active_corridor.record_entry(
            payload.plate_text,
            country_code=payload.country_code,
            checkpoint_id=payload.checkpoint_id,
            timestamp_ms=payload.timestamp_ms,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/corridor/entry", 200, elapsed_ms)
        return observation

    @app.post("/v1/corridor/exit", response_model=CorridorPassageRecord)
    async def corridor_exit(
        payload: CorridorCheckpointEventRequest,
    ) -> CorridorPassageRecord:
        start = time.perf_counter()
        record = active_corridor.record_exit(
            payload.plate_text,
            country_code=payload.country_code,
            checkpoint_id=payload.checkpoint_id,
            timestamp_ms=payload.timestamp_ms,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/corridor/exit", 200, elapsed_ms)
        return record

    @app.get("/v1/corridor/summary", response_model=CorridorAnalyticsSummary)
    async def corridor_summary() -> CorridorAnalyticsSummary:
        summary = active_corridor.summarize()
        active_metrics.record_request("/v1/corridor/summary", 200, 0.1)
        return summary

    @app.post("/v1/lez/inspect", response_model=LezInspectionResult)
    async def lez_inspect(
        payload: LezInspectRequest,
    ) -> LezInspectionResult:
        start = time.perf_counter()
        result = active_lez.inspect(
            payload.plate_text,
            country_code=payload.country_code,
            day_of_month=payload.day_of_month,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/lez/inspect", 200, elapsed_ms)
        return result

    @app.get("/v1/lez/summary", response_model=LezEnforcementSummary)
    async def lez_summary() -> LezEnforcementSummary:
        summary = active_lez.summarize()
        active_metrics.record_request("/v1/lez/summary", 200, 0.1)
        return summary

    @app.post("/v1/journey/sighting", response_model=CameraSighting)
    async def journey_sighting(
        payload: CameraSighting,
    ) -> CameraSighting:
        start = time.perf_counter()
        recorded = active_journey.record_sighting(payload)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/journey/sighting", 200, elapsed_ms)
        return recorded

    @app.post("/v1/journey/query", response_model=VehicleJourneyReport)
    async def journey_query(
        payload: JourneyQueryRequest,
    ) -> VehicleJourneyReport:
        start = time.perf_counter()
        report = active_journey.build_journey(
            payload.plate_text,
            country_code=payload.country_code,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/journey/query", 200, elapsed_ms)
        return report

    @app.post("/v1/camera/tamper/check", response_model=FrameHealthAssessment)
    async def camera_tamper_check(
        payload: CameraTamperCheckRequest,
    ) -> FrameHealthAssessment:
        start = time.perf_counter()
        raw_bytes = _decode_base64_payload(
            payload.image_base64,
            payload.mime_type,
            active_config,
        )
        grid = decode_image_to_grayscale(
            raw_bytes,
            max_payload_bytes=active_config.max_payload_bytes,
        )
        if payload.calibrate_reference:
            active_tamper.calibrate_reference(payload.camera_id, grid)
        assessment = active_tamper.evaluate_grid(payload.camera_id, grid)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/camera/tamper/check", 200, elapsed_ms)
        return assessment

    @app.get("/v1/camera/tamper/alerts", response_model=CameraTamperAlertsResponse)
    async def camera_tamper_alerts() -> CameraTamperAlertsResponse:
        alerts = active_tamper.alerted_cameras()
        active_metrics.record_request("/v1/camera/tamper/alerts", 200, 0.1)
        return CameraTamperAlertsResponse(alerted_cameras=alerts, count=len(alerts))

    @app.post("/v1/fleet/check-in", response_model=FleetCheckInObservation)
    async def fleet_check_in(
        payload: FleetCheckInRequest,
    ) -> FleetCheckInObservation:
        start = time.perf_counter()
        observation = active_fleet.check_in(
            payload.plate_text,
            country_code=payload.country_code,
            carrier_name=payload.carrier_name,
            assigned_zone=payload.assigned_zone,
            timestamp_ms=payload.timestamp_ms,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/fleet/check-in", 200, elapsed_ms)
        return observation

    @app.post("/v1/fleet/check-out", response_model=FleetTurnaroundRecord)
    async def fleet_check_out(
        payload: FleetCheckOutRequest,
    ) -> FleetTurnaroundRecord:
        start = time.perf_counter()
        record = active_fleet.check_out(
            payload.plate_text,
            country_code=payload.country_code,
            timestamp_ms=payload.timestamp_ms,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/fleet/check-out", 200, elapsed_ms)
        return record

    @app.get("/v1/fleet/summary", response_model=FleetOperationsSummary)
    async def fleet_summary() -> FleetOperationsSummary:
        summary = active_fleet.summarize()
        active_metrics.record_request("/v1/fleet/summary", 200, 0.1)
        return summary

    @app.post("/v1/toll/account", response_model=TollAccount)
    async def toll_register_account(
        payload: TollAccountRegisterRequest,
    ) -> TollAccount:
        start = time.perf_counter()
        account = active_toll.register_account(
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
        active_metrics.record_request("/v1/toll/account", 200, elapsed_ms)
        return account

    @app.post("/v1/toll/top-up", response_model=TollAccount)
    async def toll_top_up(
        payload: TollTopUpRequest,
    ) -> TollAccount:
        start = time.perf_counter()
        updated = active_toll.top_up_account(
            payload.plate_text,
            payload.amount,
            country_code=payload.country_code,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/toll/top-up", 200, elapsed_ms)
        return updated

    @app.post("/v1/toll/passage", response_model=TollTransaction)
    async def toll_process_passage(
        payload: TollPassageRequest,
    ) -> TollTransaction:
        start = time.perf_counter()
        transaction = active_toll.process_passage(
            payload.plate_text,
            timestamp_ms=payload.timestamp_ms,
            country_code=payload.country_code,
            vehicle_class=payload.vehicle_class,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/toll/passage", 200, elapsed_ms)
        return transaction

    @app.get("/v1/toll/summary", response_model=TollCollectionSummary)
    async def toll_summary() -> TollCollectionSummary:
        summary = active_toll.summary()
        active_metrics.record_request("/v1/toll/summary", 200, 0.1)
        return summary

    @app.post("/v1/enforcement/rule", response_model=EnforcementZoneRule)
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
        active_enforcement.register_rule(rule)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/enforcement/rule", 200, elapsed_ms)
        return rule

    @app.post("/v1/enforcement/exempt", response_model=EnforcementExemptResponse)
    async def enforcement_add_exempt(
        payload: EnforcementExemptRequest,
    ) -> EnforcementExemptResponse:
        start = time.perf_counter()
        normalized = active_enforcement.add_exempt_plate(
            payload.plate_text,
            country_code=payload.country_code,
            zone_id=payload.zone_id,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/enforcement/exempt", 200, elapsed_ms)
        return EnforcementExemptResponse(
            plate_text=normalized,
            country_code=payload.country_code.strip().upper(),
            zone_id=payload.zone_id,
        )

    @app.post("/v1/enforcement/evaluate", response_model=EnforcementEvaluateResponse)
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
        ticket = active_enforcement.evaluate(obs)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        active_metrics.record_request("/v1/enforcement/evaluate", 200, elapsed_ms)
        return EnforcementEvaluateResponse(issued=(ticket is not None), ticket=ticket)

    @app.get("/v1/enforcement/tickets", response_model=EnforcementTicketsResponse)
    async def enforcement_tickets() -> EnforcementTicketsResponse:
        tickets = tuple(active_enforcement.tickets())
        active_metrics.record_request("/v1/enforcement/tickets", 200, 0.1)
        return EnforcementTicketsResponse(tickets=tickets, count=len(tickets))

    @app.get("/v1/enforcement/summary", response_model=EnforcementSummary)
    async def enforcement_summary() -> EnforcementSummary:
        summary = active_enforcement.summary()
        active_metrics.record_request("/v1/enforcement/summary", 200, 0.1)
        return summary

    @app.get("/v1/active-learning/queue", response_model=ActiveLearningQueueResponse)
    async def active_learning_queue_list(limit: int = 50) -> ActiveLearningQueueResponse:
        if limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        candidates = active_al_queue.top_candidates(limit=limit)
        active_metrics.record_request("/v1/active-learning/queue", 200, 0.1)
        return ActiveLearningQueueResponse(
            candidates=candidates,
            count=len(candidates),
            total_enqueued=active_al_queue.size,
        )

    @app.post("/v1/active-learning/export", response_model=ActiveLearningExportResponse)
    async def active_learning_queue_export(
        payload: ActiveLearningExportRequest,
    ) -> ActiveLearningExportResponse:
        written_path, exported_count = active_al_queue.export_top_manifest(
            Path(payload.output_path),
            limit=payload.limit,
        )
        active_metrics.record_request("/v1/active-learning/export", 200, 0.1)
        return ActiveLearningExportResponse(
            output_path=str(written_path),
            exported_count=exported_count,
        )

    @app.delete("/v1/active-learning/queue", response_model=ActiveLearningClearResponse)
    async def active_learning_queue_clear() -> ActiveLearningClearResponse:
        cleared_count = active_al_queue.clear()
        active_metrics.record_request("/v1/active-learning/queue", 200, 0.1)
        return ActiveLearningClearResponse(cleared_count=cleared_count)

    @app.get("/v1/shadow/summary", response_model=ShadowEvaluationSummary)
    async def shadow_summary() -> ShadowEvaluationSummary:
        if shadow_runner is None:
            raise ModelLoadError("Shadow pipeline runner is not configured")
        summary = shadow_runner.summarize()
        active_metrics.record_request("/v1/shadow/summary", 200, 0.1)
        return summary

    @app.get("/v1/shadow/records", response_model=ShadowRecordsResponse)
    async def shadow_records(limit: int = 50) -> ShadowRecordsResponse:
        if limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        if shadow_runner is None:
            active_metrics.record_request("/v1/shadow/records", 200, 0.1)
            return ShadowRecordsResponse(records=(), count=0)
        records = shadow_runner.records()[-limit:]
        active_metrics.record_request("/v1/shadow/records", 200, 0.1)
        return ShadowRecordsResponse(records=records, count=len(records))

    @app.delete("/v1/shadow/records", response_model=ShadowClearResponse)
    async def shadow_records_clear() -> ShadowClearResponse:
        if shadow_runner is None:
            raise ModelLoadError("Shadow pipeline runner is not configured")
        cleared_count = shadow_runner.clear_records()
        active_metrics.record_request("/v1/shadow/records", 200, 0.1)
        return ShadowClearResponse(cleared_count=cleared_count)

    @app.get("/v1/metrics/summary", response_model=MetricsSnapshot)
    async def metrics_summary() -> MetricsSnapshot:
        active_metrics.record_request("/v1/metrics/summary", 200, 0.1)
        return active_metrics.snapshot()

    @app.get("/v1/cache/stats", response_model=CacheStatsResponse)
    async def cache_stats() -> CacheStatsResponse:
        cache = active_pipeline.cache if active_pipeline is not None else None
        active_metrics.record_request("/v1/cache/stats", 200, 0.1)
        if cache is None:
            return CacheStatsResponse(
                enabled=False,
                size=0,
                max_entries=0,
                hits=0,
                misses=0,
                hit_rate=0.0,
            )
        total_lookups = cache.hits + cache.misses
        hit_rate = round(cache.hits / float(total_lookups), 4) if total_lookups > 0 else 0.0
        return CacheStatsResponse(
            enabled=True,
            size=cache.size,
            max_entries=cache.max_entries,
            hits=cache.hits,
            misses=cache.misses,
            hit_rate=hit_rate,
        )

    @app.delete("/v1/cache", response_model=CacheClearResponse)
    async def cache_clear() -> CacheClearResponse:
        cache = active_pipeline.cache if active_pipeline is not None else None
        active_metrics.record_request("/v1/cache", 200, 0.1)
        if cache is None:
            return CacheClearResponse(cleared_entries=0, cache_enabled=False)
        cleared_entries = cache.size
        cache.clear()
        return CacheClearResponse(cleared_entries=cleared_entries, cache_enabled=True)

    return app


class AsgiResponse:
    def __init__(self, status_code: int, headers: dict[str, str], body: bytes) -> None:
        self.status_code = status_code
        self.headers = headers
        self.body = body

    @property
    def text(self) -> str:
        return self.body.decode("utf-8")

    def json(self) -> Any:
        return json.loads(self.text)


class AsgiTestClient:
    def __init__(self, app: FastAPI) -> None:
        self.app = app

    def request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        raw_body: bytes = b"",
        content_type: str | None = None,
        headers: Mapping[str, str] | None = None,
        client_host: str = "127.0.0.1",
    ) -> AsgiResponse:
        parsed = urlsplit(path)
        headers_list: list[tuple[bytes, bytes]] = [(b"host", b"testserver")]
        if json_body is not None:
            payload_bytes = json.dumps(json_body).encode("utf-8")
            headers_list.append((b"content-type", b"application/json"))
        else:
            payload_bytes = raw_body
            if content_type is not None:
                headers_list.append((b"content-type", content_type.encode("latin-1")))
        headers_list.append((b"content-length", str(len(payload_bytes)).encode("ascii")))
        if headers is not None:
            for k, v in headers.items():
                headers_list.append((k.lower().encode("latin-1"), v.encode("latin-1")))

        scope: dict[str, Any] = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": method.upper(),
            "scheme": "http",
            "path": parsed.path,
            "raw_path": parsed.path.encode("ascii"),
            "query_string": parsed.query.encode("ascii"),
            "headers": headers_list,
            "client": (client_host, 50000),
            "server": ("testserver", 80),
        }

        sent_request = False
        status_code = 500
        resp_headers: dict[str, str] = {}
        body_chunks: list[bytes] = []

        async def receive() -> dict[str, Any]:
            nonlocal sent_request
            if not sent_request:
                sent_request = True
                return {
                    "type": "http.request",
                    "body": payload_bytes,
                    "more_body": False,
                }
            return {"type": "http.disconnect"}

        async def send(message: MutableMapping[str, Any]) -> None:
            nonlocal status_code

            msg_type = message.get("type")
            if msg_type == "http.response.start":
                status_code = int(message.get("status", 200))
                for k, v in message.get("headers", []):
                    resp_headers[bytes(k).decode("latin-1").lower()] = bytes(v).decode("latin-1")
            elif msg_type == "http.response.body":
                chunk = message.get("body", b"")
                if chunk:
                    body_chunks.append(bytes(chunk))

        coro = self.app(scope, receive, send)
        try:
            while True:
                coro.send(None)
        except StopIteration:
            pass

        return AsgiResponse(
            status_code=status_code,
            headers=resp_headers,
            body=b"".join(body_chunks),
        )

    def get(
        self,
        path: str,
        *,
        headers: Mapping[str, str] | None = None,
    ) -> AsgiResponse:
        return self.request("GET", path, headers=headers)

    def post(
        self,
        path: str,
        *,
        json: Any = None,
        raw_body: bytes = b"",
        content_type: str | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> AsgiResponse:
        return self.request(
            "POST",
            path,
            json_body=json,
            raw_body=raw_body,
            content_type=content_type,
            headers=headers,
        )


__all__ = [
    "AsgiResponse",
    "AsgiTestClient",
    "SecurityAndAuditMiddleware",
    "create_app",
    "load_pipeline_from_config",
    "map_error_to_status_code",
]
