import json
import os
import uuid
from collections.abc import AsyncIterator, MutableMapping
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse

from plate_vision import __version__
from plate_vision.config.schema import ServingConfig
from plate_vision.data.active_learning import ActiveLearningQueue
from plate_vision.data.profiles import DEFAULT_PROFILE_REGISTRY
from plate_vision.db import (
    DatabaseEngine,
    MigrationRunner,
    ensure_query_indexes,
)
from plate_vision.evaluation.monitoring import DriftDetector
from plate_vision.evaluation.shadow import ShadowPipelineRunner
from plate_vision.pipeline.fast_alpr_backend import FastAlprPipeline as FastAlprPipeline
from plate_vision.pipeline.fast_alpr_backend import is_fast_alpr_available
from plate_vision.pipeline.runner import PlatePipelineProtocol
from plate_vision.pipeline.watchlist import WatchlistMatcher
from plate_vision.plugins import (
    CustomGateRulesPlugin,
    FavoritePlatesStore,
    LoyaltyVipPlugin,
    OperatorNoteStore,
    create_default_plugin_manager,
)
from plate_vision.serving._testclient import AsgiResponse, AsgiTestClient
from plate_vision.serving.alert_rules import AnomalyRuleEngine
from plate_vision.serving.auth import (
    SessionManager,
    extract_session_token,
    is_admin_only_path,
)
from plate_vision.serving.incidents import IncidentManager
from plate_vision.serving.metrics import PrometheusMetricsRegistry
from plate_vision.serving.notifications import AlertNotificationDispatcher
from plate_vision.serving.routers import (
    build_auth_router,
    build_campus_router,
    build_commerce_router,
    build_domain_router,
    build_facility_router,
    build_inference_router,
    build_operations_router,
)
from plate_vision.serving.schemas import (
    HealthStatusResponse,
    ReadinessStatusResponse,
    StructuredErrorResponse,
)
from plate_vision.serving.security import (
    SlidingWindowRateLimiter,
    resolve_cors_origin,
    verify_api_key,
    verify_client_ip,
)
from plate_vision.serving.shifts import ShiftManager
from plate_vision.serving.state import (
    ServingState,
    load_pipeline_from_config,
)
from plate_vision.serving.tickets import ParkingTicketManager
from plate_vision.serving.ui import render_scanner_html
from plate_vision.serving.webhooks import UrllibWebhookTransport, WebhookAlertDispatcher
from plate_vision.serving.worker import BackgroundWorkerService
from plate_vision.utils.exceptions import (
    CorruptedImageError,
    EmptyDetectionError,
    InferenceTimeoutError,
    InvalidInputError,
    ModelLoadError,
    PlateVisionError,
)
from plate_vision.utils.storage import (
    DatabasePredictionStore,
    InMemoryPredictionStore,
    PredictionStorageProtocol,
    SqlitePredictionStore,
)
from plate_vision.video.cameras import CameraRegistryManager
from plate_vision.video.corridor import HighwayCorridorMonitor
from plate_vision.video.enforcement import TrafficEnforcementEngine
from plate_vision.video.fleet import FleetTerminalController
from plate_vision.video.journey import MultiCameraJourneyTracker
from plate_vision.video.lez import LowEmissionZoneInspector
from plate_vision.video.parking import ParkingLotManager
from plate_vision.video.reservations import ReservationManager
from plate_vision.video.tamper import CameraTamperMonitor
from plate_vision.video.toll import TollGantryEngine
from plate_vision.video.valet import ValetManager

_TUPLE_SERVING_FIELDS: frozenset[str] = frozenset(
    {
        "allowed_mime_types",
        "api_keys",
        "cors_allowed_origins",
        "allowed_client_ips",
    }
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


def _parse_str_tuple(raw: str) -> tuple[str, ...]:
    stripped = raw.strip()
    if not stripped:
        return ()
    if stripped.startswith("["):
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, list):
                return tuple(str(item).strip() for item in parsed if str(item).strip())
        except json.JSONDecodeError:
            pass
    return tuple(item.strip() for item in stripped.split(",") if item.strip())


def _build_serving_config_from_env() -> ServingConfig:
    cfg_kwargs: dict[str, Any] = {}
    nested_prefix = "PLATE_VISION_SERVING__"
    valid_fields = ServingConfig.model_fields
    for env_key, env_val in os.environ.items():
        if not env_key.startswith(nested_prefix):
            continue
        field_name = env_key[len(nested_prefix) :].strip().lower()
        if field_name not in valid_fields:
            continue
        if field_name in _TUPLE_SERVING_FIELDS:
            cfg_kwargs[field_name] = _parse_str_tuple(env_val)
        else:
            cfg_kwargs[field_name] = env_val.strip()

    cloud_provider_env = os.environ.get("PLATE_VISION_CLOUD_OCR_PROVIDER", "").strip().lower()
    if cloud_provider_env in ("plate_recognizer", "ocr_space", "generic"):
        cfg_kwargs["cloud_ocr_provider"] = cloud_provider_env
    cloud_url_env = os.environ.get("PLATE_VISION_CLOUD_OCR_URL", "").strip()
    if cloud_url_env:
        cfg_kwargs["cloud_ocr_url"] = cloud_url_env
    cloud_key_env = os.environ.get("PLATE_VISION_CLOUD_OCR_API_KEY", "").strip()
    if cloud_key_env:
        cfg_kwargs["cloud_ocr_api_key"] = cloud_key_env

    backend_env = os.environ.get("PLATE_VISION_INFERENCE_BACKEND", "").strip().lower()
    if backend_env in ("onnx", "fast_alpr", "cloud_api"):
        cfg_kwargs["inference_backend"] = backend_env
    elif "inference_backend" not in cfg_kwargs:
        if cloud_key_env or cloud_url_env:
            cfg_kwargs["inference_backend"] = "cloud_api"
        elif is_fast_alpr_available():
            cfg_kwargs["inference_backend"] = "fast_alpr"
    if cfg_kwargs.get("inference_backend") == "fast_alpr":
        det_env = os.environ.get("PLATE_VISION_FAST_ALPR_DETECTOR_MODEL", "").strip()
        ocr_env = os.environ.get("PLATE_VISION_FAST_ALPR_OCR_MODEL", "").strip()
        if det_env:
            cfg_kwargs["fast_alpr_detector_model"] = det_env
        if ocr_env:
            cfg_kwargs["fast_alpr_ocr_model"] = ocr_env

    api_keys_env = os.environ.get("PLATE_VISION_API_KEYS", "").strip()
    if api_keys_env:
        cfg_kwargs["api_keys"] = _parse_str_tuple(api_keys_env)

    sqlite_env = os.environ.get("PLATE_VISION_AUDIT_SQLITE_PATH", "").strip()
    if sqlite_env:
        cfg_kwargs["audit_sqlite_path"] = Path(sqlite_env)

    wl_env = os.environ.get("PLATE_VISION_WATCHLIST_PATH", "").strip()
    if wl_env:
        cfg_kwargs["watchlist_json_path"] = Path(wl_env)

    al_dir_env = os.environ.get("PLATE_VISION_ACTIVE_LEARNING_EXPORT_DIR", "").strip()
    if al_dir_env:
        cfg_kwargs["active_learning_export_dir"] = Path(al_dir_env)

    domain_sqlite_env = os.environ.get("PLATE_VISION_DOMAIN_SQLITE_PATH", "").strip()
    if domain_sqlite_env:
        cfg_kwargs["domain_sqlite_path"] = Path(domain_sqlite_env)

    auth_sqlite_env = os.environ.get("PLATE_VISION_AUTH_SQLITE_PATH", "").strip()
    if auth_sqlite_env:
        cfg_kwargs["auth_sqlite_path"] = Path(auth_sqlite_env)

    wh_url_env = os.environ.get("PLATE_VISION_WEBHOOK_URL", "").strip()
    wh_secret_env = os.environ.get("PLATE_VISION_WEBHOOK_SECRET", "").strip()
    if wh_url_env:
        cfg_kwargs["webhook_endpoint_url"] = wh_url_env
    if wh_secret_env:
        cfg_kwargs["webhook_signing_secret"] = wh_secret_env

    cors_env = os.environ.get("PLATE_VISION_CORS_ORIGINS", "").strip()
    if cors_env:
        cfg_kwargs["cors_allowed_origins"] = _parse_str_tuple(cors_env)

    ips_env = os.environ.get("PLATE_VISION_ALLOWED_CLIENT_IPS", "").strip()
    if ips_env:
        cfg_kwargs["allowed_client_ips"] = _parse_str_tuple(ips_env)

    rpm_env = os.environ.get("PLATE_VISION_RATE_LIMIT_RPM", "").strip()
    if rpm_env.isdigit() and int(rpm_env) > 0:
        cfg_kwargs["rate_limit_requests_per_minute"] = int(rpm_env)
    elif "rate_limit_requests_per_minute" not in cfg_kwargs:
        cfg_kwargs["rate_limit_requests_per_minute"] = 3600

    auth_env_map = {
        "PLATE_VISION_ADMIN_USERNAME": "admin_username",
        "PLATE_VISION_ADMIN_PASSWORD": "admin_password",
        "PLATE_VISION_OPERATOR_USERNAME": "operator_username",
        "PLATE_VISION_OPERATOR_PASSWORD": "operator_password",
    }
    for env_key, cfg_field in auth_env_map.items():
        raw_auth_val = os.environ.get(env_key, "").strip()
        if raw_auth_val:
            cfg_kwargs[cfg_field] = raw_auth_val

    return ServingConfig(**cfg_kwargs)


def _env_flag(name: str, *, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    return default


class SecurityAndAuditMiddleware:
    def __init__(
        self,
        app: Any,
        config: ServingConfig,
        metrics: PrometheusMetricsRegistry,
        rate_limiter: SlidingWindowRateLimiter,
        session_manager: SessionManager | None = None,
    ) -> None:
        self.app = app
        self.config = config
        self.metrics = metrics
        self.rate_limiter = rate_limiter
        self.session_manager = session_manager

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
        if _env_flag("PLATE_VISION_TRUST_PROXY_HEADERS", default=False):
            forwarded_for = header_map.get("x-forwarded-for", "").strip()
            if forwarded_for:
                first_ip = forwarded_for.split(",", 1)[0].strip()
                if first_ip:
                    client_host = first_ip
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
                    (
                        b"access-control-allow-headers",
                        b"content-type, x-api-key, x-request-id, authorization, "
                        b"x-session-token, x-site-id",
                    ),
                ],
            )
            return

        if path not in ("/healthz", "/ping", "/readyz"):
            if not verify_client_ip(client_host, self.config.allowed_client_ips):
                self.metrics.record_error("FORBIDDEN")
                self.metrics.record_request(route="__middleware__", status_code=403, latency_ms=0.0)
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

            if path not in ("/", "/manifest.webmanifest") and not verify_api_key(
                provided_api_key, self.config.api_keys
            ):
                self.metrics.record_error("UNAUTHORIZED")
                self.metrics.record_request(route="__middleware__", status_code=401, latency_ms=0.0)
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
                self.metrics.record_request(route="__middleware__", status_code=429, latency_ms=0.0)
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

            if self.session_manager is not None and path not in (
                "/",
                "/manifest.webmanifest",
                "/healthz",
                "/ping",
                "/readyz",
                "/v1/auth/login",
                "/v1/auth/logout",
            ):
                session_token = extract_session_token(header_map)
                if session_token is not None:
                    session_user = self.session_manager.get_session(session_token)
                    if session_user is None:
                        self.metrics.record_error("UNAUTHORIZED")
                        self.metrics.record_request(
                            route="__middleware__", status_code=401, latency_ms=0.0
                        )
                        err_body = StructuredErrorResponse(
                            error_code="UNAUTHORIZED",
                            message="Invalid or expired session token",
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
                    if session_user.role != "admin" and is_admin_only_path(path, method):
                        self.metrics.record_error("FORBIDDEN")
                        self.metrics.record_request(
                            route="__middleware__", status_code=403, latency_ms=0.0
                        )
                        err_body = StructuredErrorResponse(
                            error_code="FORBIDDEN",
                            message="Admin role required for this endpoint",
                            details={"request_id": request_id, "role": session_user.role},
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

        async def send_with_headers(message: MutableMapping[str, Any]) -> None:
            if message.get("type") == "http.response.start":
                headers: list[tuple[bytes, bytes]] = list(message.get("headers", []))
                headers.append((b"x-request-id", request_id.encode("latin-1")))
                headers.append((b"x-content-type-options", b"nosniff"))
                headers.append((b"x-frame-options", b"SAMEORIGIN"))
                headers.append((b"referrer-policy", b"strict-origin-when-cross-origin"))
                forwarded_proto = header_map.get("x-forwarded-proto", "").strip().lower()
                if forwarded_proto == "https" or _env_flag(
                    "PLATE_VISION_FORCE_HSTS", default=False
                ):
                    headers.append(
                        (
                            b"strict-transport-security",
                            b"max-age=31536000; includeSubDomains",
                        )
                    )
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
    active_config = config if config is not None else _build_serving_config_from_env()
    active_metrics = metrics if metrics is not None else PrometheusMetricsRegistry()
    active_limiter = (
        rate_limiter
        if rate_limiter is not None
        else SlidingWindowRateLimiter(
            max_requests_per_window=active_config.rate_limit_requests_per_minute,
            window_seconds=60.0,
        )
    )
    db_engine = DatabaseEngine(
        os.environ.get("PLATE_VISION_DATABASE_URL")
        or (
            f"sqlite:///{active_config.domain_sqlite_path}"
            if active_config.domain_sqlite_path is not None
            else "sqlite:///:memory:"
        )
    )
    active_storage: PredictionStorageProtocol
    if storage is not None:
        active_storage = storage
    elif pipeline is not None and pipeline.storage is not None:
        active_storage = pipeline.storage
    elif db_engine.parsed.dialect == "postgresql":
        active_storage = DatabasePredictionStore(db_engine)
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
        else ParkingLotManager(
            watchlist=active_watchlist,
            db_path=active_config.domain_sqlite_path,
        )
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

    active_session_manager = SessionManager(
        admin_username=active_config.admin_username,
        admin_password=active_config.admin_password,
        operator_username=active_config.operator_username,
        operator_password=active_config.operator_password,
        ttl_seconds=active_config.session_ttl_seconds,
        db_path=active_config.auth_sqlite_path,
        engine=db_engine if db_engine.parsed.dialect == "postgresql" else None,
    )

    state = ServingState(
        config=active_config,
        metrics=active_metrics,
        rate_limiter=active_limiter,
        storage=active_storage,
        watchlist=active_watchlist,
        drift_detector=drift_detector,
        parking=active_parking,
        corridor=corridor_monitor if corridor_monitor is not None else HighwayCorridorMonitor(),
        lez=lez_inspector if lez_inspector is not None else LowEmissionZoneInspector(),
        journey=journey_tracker if journey_tracker is not None else MultiCameraJourneyTracker(),
        tamper=tamper_monitor if tamper_monitor is not None else CameraTamperMonitor(),
        fleet=fleet_controller if fleet_controller is not None else FleetTerminalController(),
        toll=(
            toll_engine
            if toll_engine is not None
            else TollGantryEngine(db_path=active_config.domain_sqlite_path)
        ),
        enforcement=(
            enforcement_engine
            if enforcement_engine is not None
            else TrafficEnforcementEngine(db_path=active_config.domain_sqlite_path)
        ),
        webhook_dispatcher=active_webhook_dispatcher,
        active_learning_queue=(
            active_learning_queue if active_learning_queue is not None else ActiveLearningQueue()
        ),
        shadow_runner=shadow_runner,
        session_manager=active_session_manager,
        cameras=CameraRegistryManager(db_path=active_config.domain_sqlite_path),
        shifts=ShiftManager(db_path=active_config.domain_sqlite_path),
        alert_rules=AnomalyRuleEngine(db_path=active_config.domain_sqlite_path),
        plugins=create_default_plugin_manager(db_path=active_config.domain_sqlite_path),
        operator_notes=OperatorNoteStore(db_path=active_config.domain_sqlite_path),
        favorites=FavoritePlatesStore(db_path=active_config.domain_sqlite_path),
        incidents=IncidentManager(db_path=active_config.domain_sqlite_path),
        tickets=ParkingTicketManager(db_path=active_config.domain_sqlite_path),
        reservations=ReservationManager(db_path=active_config.domain_sqlite_path),
        valet=ValetManager(db_path=active_config.domain_sqlite_path),
        db_engine=db_engine,
        db_migrations=(db_migrations := MigrationRunner(db_engine)),
        notifications=AlertNotificationDispatcher.from_env(engine=db_engine),
        injected_pipeline=pipeline,
    )
    db_migrations.upgrade()
    ensure_query_indexes(
        domain_db_path=active_config.domain_sqlite_path,
        audit_db_path=active_config.audit_sqlite_path,
    )
    loyalty_plugin = state.plugins.get_plugin_instance("loyalty_vip")
    if isinstance(loyalty_plugin, LoyaltyVipPlugin):
        loyalty_plugin.bind_parking(state.parking)
    gate_rules_plugin = state.plugins.get_plugin_instance("custom_gate_rules")
    if isinstance(gate_rules_plugin, CustomGateRulesPlugin):
        gate_rules_plugin.bind_notes(state.operator_notes)

    worker_enabled = _env_flag("PLATE_VISION_WORKER_ENABLED", default=True)
    raw_poll = os.environ.get("PLATE_VISION_WORKER_POLL_SECONDS", "").strip()
    try:
        worker_poll = float(raw_poll) if raw_poll else 5.0
    except ValueError:
        worker_poll = 5.0
    if worker_poll <= 0.0:
        worker_poll = 5.0
    raw_batch = os.environ.get("PLATE_VISION_WORKER_BATCH_LIMIT", "").strip()
    worker_batch = int(raw_batch) if raw_batch.isdigit() and int(raw_batch) >= 1 else 10
    worker_service = BackgroundWorkerService(
        state,
        enabled=worker_enabled,
        poll_interval_seconds=worker_poll,
        batch_limit=worker_batch,
    )
    state.worker = worker_service

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        await worker_service.start()
        try:
            yield
        finally:
            await worker_service.stop()

    app = FastAPI(
        title="Plate-Vision Inference Service",
        version=__version__,
        lifespan=lifespan,
    )
    app.add_middleware(
        SecurityAndAuditMiddleware,
        config=active_config,
        metrics=active_metrics,
        rate_limiter=active_limiter,
        session_manager=active_session_manager,
    )

    @app.exception_handler(PlateVisionError)
    async def handle_domain_error(
        request: Request,
        exc: PlateVisionError,
    ) -> JSONResponse:
        status_code = map_error_to_status_code(exc)
        active_metrics.record_error(exc.error_code)
        route_obj = request.scope.get("route")
        route_label = getattr(route_obj, "path", None) or "__unmatched__"
        active_metrics.record_request(
            route=str(route_label),
            status_code=status_code,
            latency_ms=0.0,
        )
        body = StructuredErrorResponse(
            error_code=exc.error_code,
            message=exc.message,
            details=dict(exc.details),
        )
        return JSONResponse(status_code=status_code, content=body.model_dump())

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

    @app.get("/manifest.webmanifest", include_in_schema=False)
    async def web_manifest() -> JSONResponse:
        active_metrics.record_request("/manifest.webmanifest", 200, 0.1)
        return JSONResponse(
            media_type="application/manifest+json",
            content={
                "name": "Plate-Vision ANPR ERP",
                "short_name": "Plate-Vision",
                "start_url": "/",
                "display": "standalone",
                "background_color": "#0f172a",
                "theme_color": "#0f172a",
            },
        )

    @app.api_route(
        "/healthz",
        methods=["GET", "HEAD"],
        response_model=HealthStatusResponse,
    )
    async def healthz(request: Request) -> HealthStatusResponse:
        source = request.headers.get("x-keepalive-source", "").strip() or "healthcheck"
        state.uptime_monitor.record_ping("/healthz", source=source, status_code=200)
        active_metrics.record_request("/healthz", 200, 0.1)
        return HealthStatusResponse(
            status="ok",
            service="plate-vision",
            version=__version__,
        )

    @app.api_route(
        "/ping",
        methods=["GET", "HEAD"],
        response_model=HealthStatusResponse,
    )
    async def ping(request: Request) -> HealthStatusResponse:
        source = request.headers.get("x-keepalive-source", "").strip() or "keepalive"
        state.uptime_monitor.record_ping("/ping", source=source, status_code=200)
        active_metrics.record_request("/ping", 200, 0.1)
        return HealthStatusResponse(
            status="ok",
            service="plate-vision",
            version=__version__,
        )

    @app.get("/readyz", response_model=ReadinessStatusResponse)
    async def readyz(response: Response) -> ReadinessStatusResponse:
        if state.active_pipeline is not None:
            active_metrics.record_request("/readyz", 200, 0.1)
            return ReadinessStatusResponse(
                ready=True,
                detector_loaded=True,
                recognizer_loaded=True,
            )
        if active_config.inference_backend == "cloud_api":
            ready = bool(
                active_config.cloud_ocr_api_key
                or (active_config.cloud_ocr_provider == "generic" and active_config.cloud_ocr_url)
            )
            status_code = 200 if ready else 503
            response.status_code = status_code
            active_metrics.record_request("/readyz", status_code, 0.1)
            return ReadinessStatusResponse(
                ready=ready,
                detector_loaded=ready,
                recognizer_loaded=ready,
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

    app.include_router(build_auth_router(state))
    app.include_router(build_inference_router(state))
    app.include_router(build_operations_router(state))
    app.include_router(build_domain_router(state))
    app.include_router(build_facility_router(state))
    app.include_router(build_commerce_router(state))
    app.include_router(build_campus_router(state))

    return app


__all__ = [
    "AsgiResponse",
    "AsgiTestClient",
    "SecurityAndAuditMiddleware",
    "create_app",
    "load_pipeline_from_config",
    "map_error_to_status_code",
]
