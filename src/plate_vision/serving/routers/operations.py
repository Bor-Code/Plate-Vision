import asyncio
import base64
import binascii
import time
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Response
from fastapi.responses import PlainTextResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool

from plate_vision import __version__
from plate_vision.data.active_learning import LabeledReviewRecord
from plate_vision.data.profiles import DEFAULT_PROFILE_REGISTRY
from plate_vision.db import (
    BackgroundJobRecord,
    JobQueueManager,
    JobStatus,
    MigrationRunner,
    MigrationStatusReport,
    query_audit_sql,
    query_incidents_sql,
    query_tickets_sql,
)
from plate_vision.evaluation.monitoring import DriftReport
from plate_vision.evaluation.shadow import ShadowEvaluationSummary
from plate_vision.pipeline.cloud_api_backend import CloudApiAlprPipeline, CloudApiConfig
from plate_vision.pipeline.fast_alpr_backend import (
    DEFAULT_FAST_ALPR_DETECTOR_MODEL,
    DEFAULT_FAST_ALPR_OCR_MODEL,
)
from plate_vision.pipeline.postprocess import (
    MultiCountryPostProcessor,
    postprocess_plate_text,
)
from plate_vision.pipeline.watchlist import WatchlistEntry
from plate_vision.plugins import (
    CustomGateRule,
    CustomGateRulesPlugin,
    FavoritePlateShortcut,
    LoyaltySummaryResponse,
    LoyaltyVipPlugin,
    MaintenanceRunReport,
    OperatorNote,
    OperatorPluginRunResult,
    PluginMetadata,
    ScheduledDigestPlugin,
    list_operator_plugins,
    run_operator_plugin,
)
from plate_vision.plugins.registry import PluginExecutionLog
from plate_vision.serving.alert_rules import AnomalyRule
from plate_vision.serving.backup import (
    DatabaseIntegrityReport,
    SnapshotRecord,
    SystemDiagnosticsResponse,
    build_sqlite_backup_zip_bytes,
    collect_system_diagnostics,
    create_sqlite_snapshot,
    list_sqlite_snapshots,
    resolve_configured_db_path,
    resolve_snapshot_dir,
    restore_sqlite_backup_bytes,
    run_db_integrity_check,
)
from plate_vision.serving.incidents import IncidentSeverity, IncidentStatus, SecurityIncidentReport
from plate_vision.serving.metrics import MetricsSnapshot
from plate_vision.serving.schemas import (
    ActiveLearningClearResponse,
    ActiveLearningExportRequest,
    ActiveLearningExportResponse,
    ActiveLearningQueueResponse,
    ActiveLearningReviewedExportRequest,
    ActiveLearningReviewedResponse,
    ActiveLearningReviewRequest,
    AnomalyEvaluateRequest,
    AnomalyEvaluateResponse,
    AnomalyRuleCreateRequest,
    AnomalyRuleRemoveResponse,
    AnomalyRulesResponse,
    AuditLogResponse,
    AuditPruneResponse,
    CacheClearResponse,
    CacheStatsResponse,
    CloudOcrConfigUpdateRequest,
    CloudOcrStatusResponse,
    CloudOcrTestResponse,
    CountryAutoDetectRequest,
    CountryProfilesResponse,
    CustomGateRuleCreateRequest,
    CustomGateRuleEvaluateRequest,
    CustomGateRuleEvaluateResponse,
    CustomGateRuleRemoveResponse,
    CustomGateRulesListResponse,
    DatabaseEngineStatusResponse,
    DatabaseRestoreRequest,
    DatabaseRestoreResponse,
    DatabaseSnapshotCreateRequest,
    DriftEvaluationRequest,
    ExecutiveReportResponse,
    FavoritePlateCreateRequest,
    FavoritePlateRemoveResponse,
    FavoritePlatesListResponse,
    IncidentCreateRequest,
    IncidentResolveRequest,
    IncidentsListResponse,
    JobEnqueueRequest,
    JobListResponse,
    JobProcessRequest,
    JobProcessResponse,
    MaintenanceHistoryResponse,
    NotificationConfigUpdateRequest,
    NotificationDispatchResponse,
    NotificationRetryResponse,
    NotificationStatusResponse,
    NotificationTestRequest,
    OperatorNoteCreateRequest,
    OperatorNoteRemoveResponse,
    OperatorNotesResponse,
    OperatorPluginRunRequest,
    OperatorPluginsListResponse,
    PaginatedAuditQueryResponse,
    PaginatedIncidentsQueryResponse,
    PaginatedTicketsQueryResponse,
    PlateFormatValidateRequest,
    PlateFormatValidateResponse,
    PluginConfigUpdateRequest,
    PluginListResponse,
    PluginLogsResponse,
    PluginTestRequest,
    PluginToggleRequest,
    RealtimeEventsResponse,
    ServiceInfoResponse,
    ShadowClearResponse,
    ShadowRecordsResponse,
    WatchlistBulkCreateRequest,
    WatchlistCheckRequest,
    WatchlistCheckResponse,
    WatchlistEntriesResponse,
    WatchlistEntryCreateRequest,
    WatchlistRemoveResponse,
    WebhookDeliveriesResponse,
    WebhookReplayResponse,
    WebhookTestRequest,
    WorkerToggleRequest,
)
from plate_vision.serving.security import resolve_safe_export_path
from plate_vision.serving.state import ServingState
from plate_vision.serving.tickets import TicketStatus
from plate_vision.serving.uptime import UptimeStatusSnapshot
from plate_vision.serving.webhooks import WebhookAlertEvent, WebhookDeliveryRecord
from plate_vision.serving.worker import BackgroundWorkerService, WorkerStatusSnapshot
from plate_vision.utils.exceptions import ConfigurationError, InvalidInputError, ModelLoadError
from plate_vision.utils.storage import (
    AuditStorageSummary,
    InMemoryPredictionStore,
    LocalJsonlPredictionStore,
    SqlitePredictionStore,
    format_audit_records_csv,
    search_audit_records,
    summarize_audit_records,
)


def build_operations_router(state: ServingState) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/info", response_model=ServiceInfoResponse)
    async def service_info() -> ServiceInfoResponse:
        if isinstance(state.storage, SqlitePredictionStore):
            storage_backend = "sqlite"
        elif isinstance(state.storage, LocalJsonlPredictionStore):
            storage_backend = "jsonl"
        elif isinstance(state.storage, InMemoryPredictionStore):
            storage_backend = "memory"
        else:
            storage_backend = "custom"
        if state.config.inference_backend == "fast_alpr":
            detector_model = (
                state.config.fast_alpr_detector_model or DEFAULT_FAST_ALPR_DETECTOR_MODEL
            )
            ocr_model = state.config.fast_alpr_ocr_model or DEFAULT_FAST_ALPR_OCR_MODEL
        else:
            detector_model = str(state.config.detector_onnx_path)
            ocr_model = str(state.config.recognizer_onnx_path)
        state.metrics.record_request("/v1/info", 200, 0.1)
        return ServiceInfoResponse(
            service="plate-vision",
            version=__version__,
            inference_backend=state.config.inference_backend,
            detector_model=detector_model,
            ocr_model=ocr_model,
            audit_storage_backend=storage_backend,
            watchlist_persistent=(state.watchlist.storage_path is not None),
            webhook_configured=(state.webhook_dispatcher is not None),
            registered_countries_count=len(DEFAULT_PROFILE_REGISTRY.available_codes()),
        )

    @router.get("/v1/audit/recent", response_model=AuditLogResponse)
    async def audit_recent(limit: int = 50) -> AuditLogResponse:
        if limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        records = state.storage.list_records(limit=limit)
        state.metrics.record_request("/v1/audit/recent", 200, 0.1)
        return AuditLogResponse(records=records, count=len(records))

    @router.get("/v1/audit/search", response_model=AuditLogResponse)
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
            state.storage,
            InMemoryPredictionStore | LocalJsonlPredictionStore | SqlitePredictionStore,
        ):
            matched = state.storage.search_by_plate(
                plate,
                country_code=country_code,
                limit=limit,
            )
        else:
            matched = search_audit_records(
                state.storage.list_records(),
                plate,
                country_code=country_code,
                limit=limit,
            )
        state.metrics.record_request("/v1/audit/search", 200, 0.1)
        return AuditLogResponse(records=matched, count=len(matched))

    @router.get("/v1/audit/summary", response_model=AuditStorageSummary)
    async def audit_summary() -> AuditStorageSummary:
        summary = summarize_audit_records(state.storage.list_records())
        state.metrics.record_request("/v1/audit/summary", 200, 0.1)
        return summary

    @router.get("/v1/audit/export.csv")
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
                state.storage.list_records(),
                "",
                country_code=country_code,
                limit=limit,
            )
        else:
            records = state.storage.list_records(limit=limit)
        csv_body = format_audit_records_csv(records)
        state.metrics.record_request("/v1/audit/export.csv", 200, 0.1)
        return PlainTextResponse(
            content=csv_body,
            status_code=200,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="plate_audit_export.csv"'},
        )

    @router.delete("/v1/audit/prune", response_model=AuditPruneResponse)
    async def audit_prune(older_than_epoch_ms: int) -> AuditPruneResponse:
        if older_than_epoch_ms < 0:
            raise InvalidInputError(
                "older_than_epoch_ms must be non-negative",
                details={"older_than_epoch_ms": older_than_epoch_ms},
            )
        if not isinstance(
            state.storage,
            InMemoryPredictionStore | LocalJsonlPredictionStore | SqlitePredictionStore,
        ):
            raise InvalidInputError(
                "Configured audit storage does not support retention pruning",
                details={"storage_type": type(state.storage).__name__},
            )
        deleted_count = state.storage.prune_older_than(older_than_epoch_ms)
        remaining_count = len(state.storage.list_records())
        state.metrics.record_request("/v1/audit/prune", 200, 0.1)
        return AuditPruneResponse(
            deleted_count=deleted_count,
            remaining_count=remaining_count,
            cutoff_epoch_ms=older_than_epoch_ms,
        )

    @router.post("/v1/watchlist/check", response_model=WatchlistCheckResponse)
    async def check_watchlist(
        payload: WatchlistCheckRequest,
    ) -> WatchlistCheckResponse:
        matches = state.watchlist.check(
            payload.plate_text,
            country_code=payload.country_code,
        )
        if any(m.entry.category.value in ("blocklist", "stolen", "denylist") for m in matches):
            cats = ", ".join(m.entry.category.value for m in matches)
            state.notifications.dispatch_alert(
                "watchlist_alert",
                f"Watchlist Alert: {payload.plate_text}",
                f"Plate {payload.plate_text} ({payload.country_code}, {cats}) matched.",
            )
        state.metrics.record_request("/v1/watchlist/check", 200, 0.1)
        return WatchlistCheckResponse(matches=matches, matched=bool(matches))

    @router.post("/v1/watchlist/entry", response_model=WatchlistEntry)
    async def add_watchlist_entry(
        payload: WatchlistEntryCreateRequest,
    ) -> WatchlistEntry:
        entry = WatchlistEntry(
            plate_text=payload.plate_text,
            country_code=payload.country_code,
            category=payload.category,
            note=payload.note,
        )
        added = state.watchlist.add_entry(entry)
        state.metrics.record_request("/v1/watchlist/entry", 200, 0.1)
        return added

    @router.get("/v1/watchlist/entries", response_model=WatchlistEntriesResponse)
    async def list_watchlist_entries() -> WatchlistEntriesResponse:
        entries = state.watchlist.list_entries()
        state.metrics.record_request("/v1/watchlist/entries", 200, 0.1)
        return WatchlistEntriesResponse(entries=entries, count=len(entries))

    @router.delete("/v1/watchlist/entry", response_model=WatchlistRemoveResponse)
    async def remove_watchlist_entry(
        plate_text: str,
        country_code: str = "TR",
    ) -> WatchlistRemoveResponse:
        removed = state.watchlist.remove_entry(plate_text, country_code=country_code)
        remaining = len(state.watchlist.list_entries())
        state.metrics.record_request("/v1/watchlist/entry", 200, 0.1)
        return WatchlistRemoveResponse(removed=removed, remaining_count=remaining)

    @router.post("/v1/watchlist/bulk", response_model=WatchlistEntriesResponse)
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
        state.watchlist.bulk_add_entries(new_entries)
        entries = state.watchlist.list_entries()
        state.metrics.record_request("/v1/watchlist/bulk", 200, 0.1)
        return WatchlistEntriesResponse(entries=entries, count=len(entries))

    @router.get("/v1/profiles", response_model=CountryProfilesResponse)
    async def list_country_profiles() -> CountryProfilesResponse:
        codes = DEFAULT_PROFILE_REGISTRY.available_codes()
        state.metrics.record_request("/v1/profiles", 200, 0.1)
        return CountryProfilesResponse(country_codes=codes, count=len(codes))

    @router.post("/v1/profiles/validate", response_model=PlateFormatValidateResponse)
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
        state.metrics.record_request("/v1/profiles/validate", 200, 0.1)
        return PlateFormatValidateResponse(
            country_code=checked.country_code,
            raw_text=checked.raw_text,
            normalized_text=checked.normalized_text,
            corrected_text=checked.corrected_text,
            is_valid_format=checked.is_valid_format,
            was_corrected=checked.was_corrected,
        )

    @router.post("/v1/profiles/detect", response_model=PlateFormatValidateResponse)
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
        state.metrics.record_request("/v1/profiles/detect", 200, 0.1)
        return PlateFormatValidateResponse(
            country_code=resolved.country_code,
            raw_text=resolved.raw_text,
            normalized_text=resolved.normalized_text,
            corrected_text=resolved.corrected_text,
            is_valid_format=resolved.is_valid_format,
            was_corrected=resolved.was_corrected,
        )

    @router.get("/v1/webhooks/deliveries", response_model=WebhookDeliveriesResponse)
    async def list_webhook_deliveries(limit: int = 50) -> WebhookDeliveriesResponse:
        if limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        if state.webhook_dispatcher is None:
            state.metrics.record_request("/v1/webhooks/deliveries", 200, 0.1)
            return WebhookDeliveriesResponse(
                deliveries=(),
                count=0,
                total_dispatched=0,
                delivered_count=0,
                dead_letter_count=0,
            )
        deliveries = state.webhook_dispatcher.list_deliveries(limit=limit)
        history = state.webhook_dispatcher.delivery_history
        delivered_count = sum(1 for item in history if item.delivered)
        state.metrics.record_request("/v1/webhooks/deliveries", 200, 0.1)
        return WebhookDeliveriesResponse(
            deliveries=deliveries,
            count=len(deliveries),
            total_dispatched=len(history),
            delivered_count=delivered_count,
            dead_letter_count=len(state.webhook_dispatcher.dead_letter_queue),
        )

    @router.post("/v1/webhooks/test", response_model=WebhookDeliveryRecord)
    async def send_test_webhook(payload: WebhookTestRequest) -> WebhookDeliveryRecord:
        dispatcher = state.webhook_dispatcher
        if dispatcher is None:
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
        record = await run_in_threadpool(dispatcher.dispatch, event)
        state.metrics.record_request("/v1/webhooks/test", 200, 0.1)
        return record

    @router.post("/v1/webhooks/replay", response_model=WebhookReplayResponse)
    async def replay_webhook_dead_letters() -> WebhookReplayResponse:
        dispatcher = state.webhook_dispatcher
        if dispatcher is None:
            raise ModelLoadError(
                "Webhook dispatcher is not configured",
                details={"endpoint": "/v1/webhooks/replay"},
            )
        records = await run_in_threadpool(dispatcher.replay_dead_letters)
        succeeded_count = sum(1 for item in records if item.delivered)
        state.metrics.record_request("/v1/webhooks/replay", 200, 0.1)
        return WebhookReplayResponse(
            replayed_count=len(records),
            succeeded_count=succeeded_count,
            remaining_dead_letters=len(dispatcher.dead_letter_queue),
            deliveries=records,
        )

    @router.post("/v1/monitoring/drift", response_model=DriftReport)
    async def evaluate_drift(
        payload: DriftEvaluationRequest,
    ) -> DriftReport:
        if state.drift_detector is None:
            raise ModelLoadError("Drift detector baseline is not configured")
        report = state.drift_detector.evaluate(
            current_brightness=payload.brightness,
            current_contrast=payload.contrast,
            current_confidences=payload.confidences,
        )
        state.metrics.record_request("/v1/monitoring/drift", 200, 0.1)
        return report

    @router.get("/v1/active-learning/queue", response_model=ActiveLearningQueueResponse)
    async def active_learning_queue_list(limit: int = 50) -> ActiveLearningQueueResponse:
        if limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        candidates = state.active_learning_queue.top_candidates(limit=limit)
        state.metrics.record_request("/v1/active-learning/queue", 200, 0.1)
        return ActiveLearningQueueResponse(
            candidates=candidates,
            count=len(candidates),
            total_enqueued=state.active_learning_queue.size,
        )

    @router.post("/v1/active-learning/export", response_model=ActiveLearningExportResponse)
    async def active_learning_queue_export(
        payload: ActiveLearningExportRequest,
    ) -> ActiveLearningExportResponse:
        safe_path = resolve_safe_export_path(
            payload.output_path,
            state.config.active_learning_export_dir,
        )
        written_path, exported_count = state.active_learning_queue.export_top_manifest(
            safe_path,
            limit=payload.limit,
        )
        state.metrics.record_request("/v1/active-learning/export", 200, 0.1)
        return ActiveLearningExportResponse(
            output_path=str(written_path),
            exported_count=exported_count,
        )

    @router.delete("/v1/active-learning/queue", response_model=ActiveLearningClearResponse)
    async def active_learning_queue_clear() -> ActiveLearningClearResponse:
        cleared_count = state.active_learning_queue.clear()
        state.metrics.record_request("/v1/active-learning/queue", 200, 0.1)
        return ActiveLearningClearResponse(cleared_count=cleared_count)

    @router.post("/v1/active-learning/review", response_model=LabeledReviewRecord)
    async def active_learning_review(
        payload: ActiveLearningReviewRequest,
    ) -> LabeledReviewRecord:
        record = state.active_learning_queue.review_candidate(
            payload.sample_id,
            status=payload.status,
            corrected_plate_text=payload.corrected_plate_text,
            country_code=payload.country_code,
            reviewer_note=payload.reviewer_note,
        )
        state.metrics.record_request("/v1/active-learning/review", 200, 0.1)
        return record

    @router.get("/v1/active-learning/reviewed", response_model=ActiveLearningReviewedResponse)
    async def active_learning_reviewed_list(
        limit: int = 50,
    ) -> ActiveLearningReviewedResponse:
        records = state.active_learning_queue.reviewed_records(limit=limit)
        state.metrics.record_request("/v1/active-learning/reviewed", 200, 0.1)
        return ActiveLearningReviewedResponse(records=records, count=len(records))

    @router.post(
        "/v1/active-learning/reviewed/export",
        response_model=ActiveLearningExportResponse,
    )
    async def active_learning_reviewed_export(
        payload: ActiveLearningReviewedExportRequest,
    ) -> ActiveLearningExportResponse:
        safe_path = resolve_safe_export_path(
            payload.output_path,
            state.config.active_learning_export_dir,
        )
        written_path, exported_count = state.active_learning_queue.export_reviewed_manifest(
            safe_path,
            limit=payload.limit,
        )
        state.metrics.record_request("/v1/active-learning/reviewed/export", 200, 0.1)
        return ActiveLearningExportResponse(
            output_path=str(written_path),
            exported_count=exported_count,
        )

    @router.get("/v1/shadow/summary", response_model=ShadowEvaluationSummary)
    async def shadow_summary() -> ShadowEvaluationSummary:
        if state.shadow_runner is None:
            raise ModelLoadError("Shadow pipeline runner is not configured")
        summary = state.shadow_runner.summarize()
        state.metrics.record_request("/v1/shadow/summary", 200, 0.1)
        return summary

    @router.get("/v1/shadow/records", response_model=ShadowRecordsResponse)
    async def shadow_records(limit: int = 50) -> ShadowRecordsResponse:
        if limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        if state.shadow_runner is None:
            state.metrics.record_request("/v1/shadow/records", 200, 0.1)
            return ShadowRecordsResponse(records=(), count=0)
        records = state.shadow_runner.records()[-limit:]
        state.metrics.record_request("/v1/shadow/records", 200, 0.1)
        return ShadowRecordsResponse(records=records, count=len(records))

    @router.delete("/v1/shadow/records", response_model=ShadowClearResponse)
    async def shadow_records_clear() -> ShadowClearResponse:
        if state.shadow_runner is None:
            raise ModelLoadError("Shadow pipeline runner is not configured")
        cleared_count = state.shadow_runner.clear_records()
        state.metrics.record_request("/v1/shadow/records", 200, 0.1)
        return ShadowClearResponse(cleared_count=cleared_count)

    @router.get("/v1/metrics/summary", response_model=MetricsSnapshot)
    async def metrics_summary() -> MetricsSnapshot:
        state.metrics.record_request("/v1/metrics/summary", 200, 0.1)
        return state.metrics.snapshot()

    @router.get("/v1/cache/stats", response_model=CacheStatsResponse)
    async def cache_stats() -> CacheStatsResponse:
        cache = state.active_pipeline.cache if state.active_pipeline is not None else None
        state.metrics.record_request("/v1/cache/stats", 200, 0.1)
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

    @router.delete("/v1/cache", response_model=CacheClearResponse)
    async def cache_clear() -> CacheClearResponse:
        cache = state.active_pipeline.cache if state.active_pipeline is not None else None
        state.metrics.record_request("/v1/cache", 200, 0.1)
        if cache is None:
            return CacheClearResponse(cleared_entries=0, cache_enabled=False)
        cleared_entries = cache.size
        cache.clear()
        return CacheClearResponse(cleared_entries=cleared_entries, cache_enabled=True)

    @router.get("/v1/events/recent", response_model=RealtimeEventsResponse)
    async def list_realtime_events(
        after_id: int = 0,
        limit: int = 25,
    ) -> RealtimeEventsResponse:
        if limit < 1:
            raise InvalidInputError(
                "limit must be >= 1",
                details={"limit": limit},
            )
        events = state.event_hub.recent(after_id=after_id, limit=limit)
        state.metrics.record_request("/v1/events/recent", 200, 0.1)
        return RealtimeEventsResponse(
            events=events,
            count=len(events),
            last_event_id=state.event_hub.last_event_id,
        )

    @router.get("/v1/events/stream")
    async def stream_realtime_events(
        after_id: int = 0,
        max_events: int | None = None,
        heartbeat_seconds: float = 15.0,
    ) -> StreamingResponse:
        if max_events is not None and max_events < 1:
            raise InvalidInputError(
                "max_events must be >= 1",
                details={"max_events": max_events},
            )
        wait_timeout = min(max(heartbeat_seconds, 0.1), 30.0)

        async def _event_generator() -> AsyncIterator[str]:
            cursor = max(0, after_id)
            sent = 0
            initial = state.event_hub.recent(after_id=cursor, limit=50)
            for ev in initial:
                yield state.event_hub.format_sse(ev)
                cursor = ev.event_id
                sent += 1
                if max_events is not None and sent >= max_events:
                    return
            yield ": connected\n\n"
            try:
                while max_events is None or sent < max_events:
                    batch = await run_in_threadpool(
                        state.event_hub.wait_for_events,
                        after_id=cursor,
                        timeout_seconds=wait_timeout,
                    )
                    if not batch:
                        yield ": ping\n\n"
                        continue
                    for ev in batch:
                        yield state.event_hub.format_sse(ev)
                        cursor = ev.event_id
                        sent += 1
                        if max_events is not None and sent >= max_events:
                            return
            except asyncio.CancelledError:
                return

        state.metrics.record_request("/v1/events/stream", 200, 0.1)
        return StreamingResponse(
            _event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @router.get("/v1/alerts/rules", response_model=AnomalyRulesResponse)
    async def list_anomaly_rules() -> AnomalyRulesResponse:
        rules = state.alert_rules.list_rules()
        state.metrics.record_request("/v1/alerts/rules", 200, 0.1)
        return AnomalyRulesResponse(rules=rules, count=len(rules))

    @router.post("/v1/alerts/rules", response_model=AnomalyRule)
    async def upsert_anomaly_rule(payload: AnomalyRuleCreateRequest) -> AnomalyRule:
        rule = state.alert_rules.upsert_rule(
            AnomalyRule(
                rule_id=payload.rule_id,
                rule_type=payload.rule_type,
                enabled=payload.enabled,
                threshold_minutes=payload.threshold_minutes,
                start_hour_utc=payload.start_hour_utc,
                end_hour_utc=payload.end_hour_utc,
                window_minutes=payload.window_minutes,
                max_events_in_window=payload.max_events_in_window,
                description=payload.description,
            )
        )
        state.metrics.record_request("/v1/alerts/rules", 200, 0.1)
        return rule

    @router.delete("/v1/alerts/rules/{rule_id}", response_model=AnomalyRuleRemoveResponse)
    async def remove_anomaly_rule(rule_id: str) -> AnomalyRuleRemoveResponse:
        removed = state.alert_rules.remove_rule(rule_id)
        state.metrics.record_request("/v1/alerts/rules/{rule_id}", 200, 0.1)
        return AnomalyRuleRemoveResponse(rule_id=rule_id, removed=removed)

    @router.post("/v1/alerts/evaluate", response_model=AnomalyEvaluateResponse)
    async def evaluate_anomaly_rules(payload: AnomalyEvaluateRequest) -> AnomalyEvaluateResponse:
        alerts = state.alert_rules.evaluate_parking(
            state.parking,
            now_epoch_ms=payload.now_epoch_ms,
        )
        for al in alerts:
            state.event_hub.publish(
                event_type="anomaly_alert",
                plate_text=al.plate_text,
                country_code=al.country_code,
                summary=al.summary,
                severity="warn",
            )
            state.plugins.dispatch(
                "anomaly_alert",
                {
                    "plate_text": al.plate_text,
                    "country_code": al.country_code,
                    "rule_type": al.rule_type,
                    "summary": al.summary,
                },
            )
            state.notifications.dispatch_alert(
                "anomaly_alert",
                f"Anomaly Alert: {al.plate_text}",
                al.summary,
            )
        state.metrics.record_request("/v1/alerts/evaluate", 200, 0.1)
        return AnomalyEvaluateResponse(alerts=alerts, count=len(alerts))

    @router.get("/v1/admin/diagnostics", response_model=SystemDiagnosticsResponse)
    async def admin_system_diagnostics() -> SystemDiagnosticsResponse:
        diag = collect_system_diagnostics(state)
        state.metrics.record_request("/v1/admin/diagnostics", 200, 0.1)
        return diag

    @router.get("/v1/admin/backup.zip")
    async def admin_sqlite_backup_zip() -> Response:
        zip_bytes = await run_in_threadpool(build_sqlite_backup_zip_bytes, state)
        state.metrics.record_request("/v1/admin/backup.zip", 200, 0.1)
        return Response(
            content=zip_bytes,
            status_code=200,
            media_type="application/zip",
            headers={
                "Content-Disposition": 'attachment; filename="plate_vision_backup.zip"',
            },
        )

    @router.get("/v1/admin/db/status", response_model=DatabaseEngineStatusResponse)
    async def admin_database_engine_status() -> DatabaseEngineStatusResponse:
        runner = state.db_migrations or MigrationRunner(state.db_engine)
        health = state.db_engine.health_check()
        migrations = runner.status()
        state.metrics.record_request("/v1/admin/db/status", 200, 0.1)
        return DatabaseEngineStatusResponse(health=health, migrations=migrations)

    @router.post("/v1/admin/db/migrate", response_model=MigrationStatusReport)
    async def admin_database_run_migrations() -> MigrationStatusReport:
        runner = state.db_migrations or MigrationRunner(state.db_engine)
        report = runner.upgrade()
        state.metrics.record_request("/v1/admin/db/migrate", 200, 0.1)
        return report

    @router.get("/v1/admin/db/query/audit", response_model=PaginatedAuditQueryResponse)
    async def admin_query_audit_paginated(
        plate: str = "",
        country_code: str = "",
        from_epoch_ms: int | None = None,
        to_epoch_ms: int | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedAuditQueryResponse:
        records, meta = query_audit_sql(
            state.storage,
            plate_query=plate,
            country_code=country_code,
            from_epoch_ms=from_epoch_ms,
            to_epoch_ms=to_epoch_ms,
            page=page,
            page_size=page_size,
        )
        state.metrics.record_request("/v1/admin/db/query/audit", 200, 0.1)
        return PaginatedAuditQueryResponse(records=records, meta=meta)

    @router.get("/v1/db/query/tickets", response_model=PaginatedTicketsQueryResponse)
    async def query_tickets_paginated(
        plate: str = "",
        status: TicketStatus | None = None,
        zone_id: str = "",
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedTicketsQueryResponse:
        items, meta = query_tickets_sql(
            state.tickets,
            plate_query=plate,
            status=status,
            zone_id=zone_id,
            page=page,
            page_size=page_size,
        )
        state.metrics.record_request("/v1/db/query/tickets", 200, 0.1)
        return PaginatedTicketsQueryResponse(tickets=items, meta=meta)

    @router.get("/v1/db/query/incidents", response_model=PaginatedIncidentsQueryResponse)
    async def query_incidents_paginated(
        plate: str = "",
        status: IncidentStatus | None = None,
        severity: IncidentSeverity | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedIncidentsQueryResponse:
        items, meta = query_incidents_sql(
            state.incidents,
            plate_query=plate,
            status=status,
            severity=severity,
            page=page,
            page_size=page_size,
        )
        state.metrics.record_request("/v1/db/query/incidents", 200, 0.1)
        return PaginatedIncidentsQueryResponse(incidents=items, meta=meta)

    @router.get("/v1/plugins", response_model=PluginListResponse)
    async def list_registered_plugins() -> PluginListResponse:
        plugins = state.plugins.list_plugins()
        state.metrics.record_request("/v1/plugins", 200, 0.1)
        return PluginListResponse(plugins=plugins, count=len(plugins))

    @router.post("/v1/plugins/{plugin_id}/toggle", response_model=PluginMetadata)
    async def toggle_plugin_state(
        plugin_id: str,
        payload: PluginToggleRequest,
    ) -> PluginMetadata:
        meta = state.plugins.set_enabled(plugin_id, payload.enabled)
        state.metrics.record_request("/v1/plugins/{plugin_id}/toggle", 200, 0.1)
        return meta

    @router.post("/v1/plugins/{plugin_id}/config", response_model=PluginMetadata)
    async def update_plugin_config(
        plugin_id: str,
        payload: PluginConfigUpdateRequest,
    ) -> PluginMetadata:
        meta = state.plugins.update_config(plugin_id, payload.config)
        state.metrics.record_request("/v1/plugins/{plugin_id}/config", 200, 0.1)
        return meta

    @router.post("/v1/plugins/{plugin_id}/test", response_model=PluginExecutionLog)
    async def test_registered_plugin(
        plugin_id: str,
        payload: PluginTestRequest,
    ) -> PluginExecutionLog:
        log_entry = state.plugins.test_plugin(plugin_id, message=payload.message)
        state.metrics.record_request("/v1/plugins/{plugin_id}/test", 200, 0.1)
        return log_entry

    @router.get("/v1/plugins/logs", response_model=PluginLogsResponse)
    async def list_plugin_execution_logs(limit: int = 30) -> PluginLogsResponse:
        logs = state.plugins.recent_logs(limit=limit)
        state.metrics.record_request("/v1/plugins/logs", 200, 0.1)
        return PluginLogsResponse(logs=logs, count=len(logs))

    @router.get("/v1/plugins/loyalty/summary", response_model=LoyaltySummaryResponse)
    async def plugin_loyalty_summary() -> LoyaltySummaryResponse:
        plugin = state.plugins.get_plugin_instance("loyalty_vip")
        if not isinstance(plugin, LoyaltyVipPlugin):
            return LoyaltySummaryResponse(
                threshold_visits=5,
                total_tracked_plates=0,
                auto_vip_count=0,
                records=(),
            )
        meta = state.plugins.get_plugin("loyalty_vip")
        state.metrics.record_request("/v1/plugins/loyalty/summary", 200, 0.1)
        return plugin.summary(meta.config)

    @router.get("/v1/reports/executive", response_model=ExecutiveReportResponse)
    async def executive_summary_report() -> ExecutiveReportResponse:
        audit_records = state.storage.list_records(limit=10_000)
        audit_summary = summarize_audit_records(audit_records)
        plugins = state.plugins.list_plugins()
        shifts = state.shifts.list_shifts(limit=500)
        loyalty_plugin = state.plugins.get_plugin_instance("loyalty_vip")
        vip_count = 0
        if isinstance(loyalty_plugin, LoyaltyVipPlugin):
            loyalty_meta = state.plugins.get_plugin("loyalty_vip")
            vip_count = loyalty_plugin.summary(loyalty_meta.config).auto_vip_count
        occ = state.parking.occupancy_count
        cap = max(1, state.parking.capacity)
        state.metrics.record_request("/v1/reports/executive", 200, 0.1)
        return ExecutiveReportResponse(
            generated_epoch_ms=int(time.time() * 1000),
            occupancy_count=occ,
            capacity=cap,
            occupancy_percent=round((occ / cap) * 100.0, 2),
            total_revenue=state.parking.total_revenue(),
            currency="TRY",
            audit_records_count=audit_summary.total_records,
            unique_plates_count=audit_summary.unique_plates,
            watchlist_entries_count=len(state.watchlist.list_entries()),
            subscriptions_count=len(state.parking.list_subscriptions()),
            shifts_count=len(shifts),
            shifts_collected_revenue=round(sum(s.collected_revenue for s in shifts), 2),
            enabled_plugins_count=sum(1 for p in plugins if p.enabled),
            total_plugins_count=len(plugins),
            loyalty_auto_vip_count=vip_count,
            anomaly_rules_count=len(state.alert_rules.list_rules()),
        )

    @router.get("/v1/operator/plugins", response_model=OperatorPluginsListResponse)
    async def operator_list_plugins() -> OperatorPluginsListResponse:
        items = list_operator_plugins()
        state.metrics.record_request("/v1/operator/plugins", 200, 0.1)
        return OperatorPluginsListResponse(plugins=items, count=len(items))

    @router.post("/v1/operator/plugins/{plugin_id}/run", response_model=OperatorPluginRunResult)
    async def operator_run_plugin(
        plugin_id: str,
        payload: OperatorPluginRunRequest,
    ) -> OperatorPluginRunResult:
        res = run_operator_plugin(
            plugin_id,
            parking=state.parking,
            watchlist=state.watchlist,
            plate_text=payload.plate_text,
            country_code=payload.country_code,
            duration_minutes=payload.duration_minutes,
        )
        state.metrics.record_request("/v1/operator/plugins/{plugin_id}/run", 200, 0.1)
        return res

    @router.get("/v1/operator/notes", response_model=OperatorNotesResponse)
    async def operator_list_notes(limit: int = 30) -> OperatorNotesResponse:
        notes = state.operator_notes.list_notes(limit=limit)
        state.metrics.record_request("/v1/operator/notes", 200, 0.1)
        return OperatorNotesResponse(notes=notes, count=len(notes))

    @router.post("/v1/operator/notes", response_model=OperatorNote)
    async def operator_add_note(payload: OperatorNoteCreateRequest) -> OperatorNote:
        note = state.operator_notes.add_note(
            author=payload.author,
            content=payload.content,
            plate_text=payload.plate_text,
            priority=payload.priority,
        )
        state.metrics.record_request("/v1/operator/notes", 200, 0.1)
        return note

    @router.delete("/v1/operator/notes/{note_id}", response_model=OperatorNoteRemoveResponse)
    async def operator_delete_note(note_id: str) -> OperatorNoteRemoveResponse:
        removed = state.operator_notes.remove_note(note_id)
        state.metrics.record_request("/v1/operator/notes/{note_id}", 200, 0.1)
        return OperatorNoteRemoveResponse(note_id=note_id, removed=removed)

    @router.get("/v1/plugins/rules", response_model=CustomGateRulesListResponse)
    async def list_custom_gate_rules() -> CustomGateRulesListResponse:
        plugin = state.plugins.get_plugin_instance("custom_gate_rules")
        rules = plugin.list_rules() if isinstance(plugin, CustomGateRulesPlugin) else ()
        state.metrics.record_request("/v1/plugins/rules", 200, 0.1)
        return CustomGateRulesListResponse(rules=rules, count=len(rules))

    @router.post("/v1/plugins/rules", response_model=CustomGateRule)
    async def create_custom_gate_rule(
        payload: CustomGateRuleCreateRequest,
    ) -> CustomGateRule:
        plugin = state.plugins.get_plugin_instance("custom_gate_rules")
        if not isinstance(plugin, CustomGateRulesPlugin):
            raise InvalidInputError("custom_gate_rules plugin is not registered")
        rule = plugin.add_rule(
            name=payload.name,
            condition_type=payload.condition_type,
            condition_value=payload.condition_value,
            action_type=payload.action_type,
            enabled=payload.enabled,
        )
        state.metrics.record_request("/v1/plugins/rules", 200, 0.1)
        return rule

    @router.delete("/v1/plugins/rules/{rule_id}", response_model=CustomGateRuleRemoveResponse)
    async def delete_custom_gate_rule(rule_id: str) -> CustomGateRuleRemoveResponse:
        plugin = state.plugins.get_plugin_instance("custom_gate_rules")
        removed = (
            plugin.remove_rule(rule_id) if isinstance(plugin, CustomGateRulesPlugin) else False
        )
        state.metrics.record_request("/v1/plugins/rules/{rule_id}", 200, 0.1)
        return CustomGateRuleRemoveResponse(rule_id=rule_id, removed=removed)

    @router.post("/v1/plugins/rules/evaluate", response_model=CustomGateRuleEvaluateResponse)
    async def evaluate_custom_gate_rules(
        payload: CustomGateRuleEvaluateRequest,
    ) -> CustomGateRuleEvaluateResponse:
        plugin = state.plugins.get_plugin_instance("custom_gate_rules")
        matches = (
            plugin.evaluate(
                payload.event_type,
                {
                    "plate_text": payload.plate_text,
                    "country_code": payload.country_code,
                    "timestamp_ms": payload.timestamp_ms,
                },
            )
            if isinstance(plugin, CustomGateRulesPlugin)
            else ()
        )
        state.metrics.record_request("/v1/plugins/rules/evaluate", 200, 0.1)
        return CustomGateRuleEvaluateResponse(matches=matches, count=len(matches))

    @router.post("/v1/plugins/maintenance/run", response_model=MaintenanceRunReport)
    async def run_maintenance_digest_now(now_epoch_ms: int | None = None) -> MaintenanceRunReport:
        plugin = state.plugins.get_plugin_instance("scheduled_digest")
        if not isinstance(plugin, ScheduledDigestPlugin):
            raise InvalidInputError("scheduled_digest plugin is not registered")
        report = plugin.run_maintenance(
            parking=state.parking,
            reservations=state.reservations,
            plugin_manager=state.plugins,
            now_epoch_ms=now_epoch_ms,
        )
        state.metrics.record_request("/v1/plugins/maintenance/run", 200, 0.1)
        return report

    @router.get("/v1/plugins/maintenance/history", response_model=MaintenanceHistoryResponse)
    async def get_maintenance_digest_history(limit: int = 20) -> MaintenanceHistoryResponse:
        plugin = state.plugins.get_plugin_instance("scheduled_digest")
        runs = plugin.history(limit=limit) if isinstance(plugin, ScheduledDigestPlugin) else ()
        state.metrics.record_request("/v1/plugins/maintenance/history", 200, 0.1)
        return MaintenanceHistoryResponse(runs=runs, count=len(runs))

    @router.get("/v1/operator/favorites", response_model=FavoritePlatesListResponse)
    async def list_operator_favorites() -> FavoritePlatesListResponse:
        items = state.favorites.list_favorites()
        state.metrics.record_request("/v1/operator/favorites", 200, 0.1)
        return FavoritePlatesListResponse(favorites=items, count=len(items))

    @router.post("/v1/operator/favorites", response_model=FavoritePlateShortcut)
    async def add_operator_favorite(payload: FavoritePlateCreateRequest) -> FavoritePlateShortcut:
        rec = state.favorites.upsert_favorite(
            payload.plate_text,
            country_code=payload.country_code,
            label=payload.label,
            default_zone=payload.default_zone,
        )
        state.metrics.record_request("/v1/operator/favorites", 200, 0.1)
        return rec

    @router.delete(
        "/v1/operator/favorites/{plate_text}",
        response_model=FavoritePlateRemoveResponse,
    )
    async def remove_operator_favorite(plate_text: str) -> FavoritePlateRemoveResponse:
        removed = state.favorites.remove_favorite(plate_text)
        state.metrics.record_request("/v1/operator/favorites/{plate_text}", 200, 0.1)
        return FavoritePlateRemoveResponse(plate_text=plate_text.strip().upper(), removed=removed)

    @router.get("/v1/incidents", response_model=IncidentsListResponse)
    async def list_security_incidents(
        status: IncidentStatus | None = None,
        limit: int = 50,
    ) -> IncidentsListResponse:
        items = state.incidents.list_incidents(status=status, limit=limit)
        state.metrics.record_request("/v1/incidents", 200, 0.1)
        return IncidentsListResponse(incidents=items, count=len(items))

    @router.post("/v1/incidents", response_model=SecurityIncidentReport)
    async def create_security_incident(payload: IncidentCreateRequest) -> SecurityIncidentReport:
        rec = state.incidents.create_incident(
            plate_text=payload.plate_text,
            country_code=payload.country_code,
            category=payload.category,
            severity=payload.severity,
            reported_by=payload.reported_by,
            description=payload.description,
            camera_id=payload.camera_id,
        )
        state.metrics.record_request("/v1/incidents", 200, 0.1)
        return rec

    @router.post("/v1/incidents/{incident_id}/resolve", response_model=SecurityIncidentReport)
    async def resolve_security_incident(
        incident_id: str,
        payload: IncidentResolveRequest,
    ) -> SecurityIncidentReport:
        rec = state.incidents.resolve_incident(
            incident_id,
            resolution_note=payload.resolution_note,
        )
        state.metrics.record_request("/v1/incidents/{incident_id}/resolve", 200, 0.1)
        return rec

    @router.get("/v1/admin/jobs", response_model=JobListResponse)
    async def admin_list_background_jobs(
        status: JobStatus | None = None,
        limit: int = 50,
    ) -> JobListResponse:
        queue = state.job_queue or JobQueueManager(state.db_engine)
        jobs = queue.list_jobs(status=status, limit=limit)
        stats = queue.stats()
        state.metrics.record_request("/v1/admin/jobs", 200, 0.1)
        return JobListResponse(jobs=jobs, stats=stats, count=len(jobs))

    @router.post("/v1/admin/jobs", response_model=BackgroundJobRecord)
    async def admin_enqueue_background_job(
        payload: JobEnqueueRequest,
    ) -> BackgroundJobRecord:
        queue = state.job_queue or JobQueueManager(state.db_engine)
        job = queue.enqueue(
            payload.job_type,
            payload.payload,
            max_attempts=payload.max_attempts,
            delay_ms=payload.delay_ms,
        )
        state.metrics.record_request("/v1/admin/jobs", 200, 0.1)
        return job

    @router.post("/v1/admin/jobs/process", response_model=JobProcessResponse)
    async def admin_process_background_jobs(
        payload: JobProcessRequest,
    ) -> JobProcessResponse:
        queue = state.job_queue or JobQueueManager(state.db_engine)
        processed = queue.process_due_jobs(
            state.execute_background_job,
            now_epoch_ms=payload.now_epoch_ms,
            limit=payload.limit,
        )
        stats = queue.stats()
        state.metrics.record_request("/v1/admin/jobs/process", 200, 0.1)
        return JobProcessResponse(processed=processed, count=len(processed), stats=stats)

    @router.post("/v1/admin/jobs/{job_id}/retry", response_model=BackgroundJobRecord)
    async def admin_retry_background_job(job_id: str) -> BackgroundJobRecord:
        queue = state.job_queue or JobQueueManager(state.db_engine)
        rec = queue.retry_job(job_id)
        state.metrics.record_request("/v1/admin/jobs/{job_id}/retry", 200, 0.1)
        return rec

    @router.get("/v1/admin/db/integrity", response_model=DatabaseIntegrityReport)
    async def admin_database_integrity_check() -> DatabaseIntegrityReport:
        report = await run_in_threadpool(run_db_integrity_check, state)
        state.metrics.record_request("/v1/admin/db/integrity", 200, 0.1)
        return report

    @router.get("/v1/admin/db/snapshots", response_model=list[SnapshotRecord])
    async def admin_list_database_snapshots() -> list[SnapshotRecord]:
        snap_dir = resolve_snapshot_dir(state)
        snaps = list_sqlite_snapshots(snap_dir)
        state.metrics.record_request("/v1/admin/db/snapshots", 200, 0.1)
        return list(snaps)

    @router.post("/v1/admin/db/snapshots", response_model=SnapshotRecord)
    async def admin_create_database_snapshot(
        payload: DatabaseSnapshotCreateRequest,
    ) -> SnapshotRecord:
        source_path = resolve_configured_db_path(state, payload.db_name)
        snap_dir = resolve_snapshot_dir(state)
        record = await run_in_threadpool(
            create_sqlite_snapshot,
            source_path,
            snap_dir,
            db_name=payload.db_name,
            max_snapshots=payload.max_snapshots,
        )
        state.metrics.record_request("/v1/admin/db/snapshots", 200, 0.1)
        return record

    @router.post("/v1/admin/db/restore", response_model=DatabaseRestoreResponse)
    async def admin_restore_database_snapshot(
        payload: DatabaseRestoreRequest,
    ) -> DatabaseRestoreResponse:
        target_path = resolve_configured_db_path(state, payload.db_name)
        if payload.snapshot_name:
            clean_name = payload.snapshot_name.strip()
            if "/" in clean_name or "\\" in clean_name or ".." in clean_name:
                raise InvalidInputError("Invalid snapshot_name")
            snap_path = resolve_snapshot_dir(state) / clean_name
            if not snap_path.exists():
                raise InvalidInputError(
                    f"Snapshot not found: {clean_name}",
                    details={"snapshot_name": clean_name},
                )
            raw_bytes = snap_path.read_bytes()
        elif payload.backup_base64:
            try:
                raw_bytes = base64.b64decode(payload.backup_base64.encode("ascii"), validate=True)
            except (binascii.Error, ValueError) as exc:
                raise InvalidInputError(f"Invalid backup_base64 payload: {exc}") from exc
        else:
            raise InvalidInputError("Provide snapshot_name or backup_base64")

        restored_bytes = await run_in_threadpool(
            restore_sqlite_backup_bytes, target_path, raw_bytes
        )
        integrity = await run_in_threadpool(run_db_integrity_check, state)
        state.metrics.record_request("/v1/admin/db/restore", 200, 0.1)
        return DatabaseRestoreResponse(
            db_name=payload.db_name,
            restored_bytes=restored_bytes,
            integrity_ok=integrity.all_ok,
        )

    def _resolve_worker() -> BackgroundWorkerService:
        if isinstance(state.worker, BackgroundWorkerService):
            return state.worker
        svc = BackgroundWorkerService(state)
        state.worker = svc
        return svc

    @router.get("/v1/admin/worker/status", response_model=WorkerStatusSnapshot)
    async def admin_worker_status() -> WorkerStatusSnapshot:
        snap = _resolve_worker().status()
        state.metrics.record_request("/v1/admin/worker/status", 200, 0.1)
        return snap

    @router.post("/v1/admin/worker/trigger", response_model=WorkerStatusSnapshot)
    async def admin_worker_trigger() -> WorkerStatusSnapshot:
        snap = await _resolve_worker().run_once()
        state.metrics.record_request("/v1/admin/worker/trigger", 200, 0.1)
        return snap

    @router.post("/v1/admin/worker/toggle", response_model=WorkerStatusSnapshot)
    async def admin_worker_toggle(payload: WorkerToggleRequest) -> WorkerStatusSnapshot:
        snap = await _resolve_worker().set_enabled(payload.enabled)
        state.metrics.record_request("/v1/admin/worker/toggle", 200, 0.1)
        return snap

    @router.get("/v1/admin/notifications/status", response_model=NotificationStatusResponse)
    async def admin_notifications_status(
        limit: int = 30,
        failed_only: bool = False,
    ) -> NotificationStatusResponse:
        deliveries = state.notifications.recent_deliveries(limit=limit, failed_only=failed_only)
        state.metrics.record_request("/v1/admin/notifications/status", 200, 0.1)
        return NotificationStatusResponse(
            config=state.notifications.public_config(),
            deliveries=deliveries,
            count=len(deliveries),
        )

    @router.post("/v1/admin/notifications/config", response_model=NotificationStatusResponse)
    async def admin_update_notifications_config(
        payload: NotificationConfigUpdateRequest,
    ) -> NotificationStatusResponse:
        public_cfg = state.notifications.update_config(
            telegram_enabled=payload.telegram_enabled,
            telegram_bot_token=payload.telegram_bot_token,
            telegram_chat_id=payload.telegram_chat_id,
            email_enabled=payload.email_enabled,
            smtp_host=payload.smtp_host,
            smtp_port=payload.smtp_port,
            smtp_username=payload.smtp_username,
            smtp_password=payload.smtp_password,
            smtp_from=payload.smtp_from,
            smtp_to=payload.smtp_to,
            smtp_use_tls=payload.smtp_use_tls,
            message_template=payload.message_template,
        )
        deliveries = state.notifications.recent_deliveries(limit=30)
        state.metrics.record_request("/v1/admin/notifications/config", 200, 0.1)
        return NotificationStatusResponse(
            config=public_cfg,
            deliveries=deliveries,
            count=len(deliveries),
        )

    @router.post("/v1/admin/notifications/test", response_model=NotificationDispatchResponse)
    async def admin_test_notifications(
        payload: NotificationTestRequest,
    ) -> NotificationDispatchResponse:
        deliveries = await run_in_threadpool(state.notifications.send_test, payload.message)
        state.metrics.record_request("/v1/admin/notifications/test", 200, 0.1)
        return NotificationDispatchResponse(deliveries=deliveries, sent_count=len(deliveries))

    @router.post(
        "/v1/admin/notifications/retry/{delivery_id}",
        response_model=NotificationRetryResponse,
    )
    async def admin_retry_notification(delivery_id: str) -> NotificationRetryResponse:
        delivery = await run_in_threadpool(state.notifications.retry_delivery, delivery_id)
        state.metrics.record_request("/v1/admin/notifications/retry", 200, 0.1)
        return NotificationRetryResponse(
            original_delivery_id=delivery_id,
            delivery=delivery,
        )

    def _resolve_cloud_pipeline() -> CloudApiAlprPipeline:
        if isinstance(state.active_pipeline, CloudApiAlprPipeline):
            return state.active_pipeline
        cloud_cfg = CloudApiConfig(
            provider=state.config.cloud_ocr_provider,
            endpoint_url=state.config.cloud_ocr_url,
            api_key=state.config.cloud_ocr_api_key,
            timeout_seconds=max(state.config.timeout_seconds, 10.0),
        )
        pipe = CloudApiAlprPipeline(
            config=cloud_cfg,
            max_payload_bytes=state.config.max_payload_bytes,
            storage=state.storage,
        )
        if state.config.inference_backend == "cloud_api" and state.injected_pipeline is None:
            state.active_pipeline = pipe
        return pipe

    def _build_cloud_status_response(pipe: CloudApiAlprPipeline) -> CloudOcrStatusResponse:
        stats = pipe.get_stats()
        return CloudOcrStatusResponse(
            inference_backend=state.config.inference_backend,
            cloud_active=(state.config.inference_backend == "cloud_api"),
            provider=stats.provider,
            endpoint_url=stats.endpoint_url,
            has_api_key=stats.has_api_key,
            stats=stats,
        )

    @router.get("/v1/admin/cloud-ocr/status", response_model=CloudOcrStatusResponse)
    async def admin_cloud_ocr_status() -> CloudOcrStatusResponse:
        pipe = _resolve_cloud_pipeline()
        state.metrics.record_request("/v1/admin/cloud-ocr/status", 200, 0.1)
        return _build_cloud_status_response(pipe)

    @router.post("/v1/admin/cloud-ocr/config", response_model=CloudOcrStatusResponse)
    async def admin_cloud_ocr_config(
        payload: CloudOcrConfigUpdateRequest,
    ) -> CloudOcrStatusResponse:
        clean_url = (payload.endpoint_url or "").strip() or None
        clean_key = (
            payload.api_key.strip()
            if payload.api_key is not None and payload.api_key.strip()
            else state.config.cloud_ocr_api_key
        )
        updates: dict[str, object] = {
            "cloud_ocr_provider": payload.provider,
            "cloud_ocr_url": clean_url,
            "cloud_ocr_api_key": clean_key,
        }
        if payload.activate_backend:
            updates["inference_backend"] = "cloud_api"
        state.config = state.config.model_copy(update=updates)
        if state.injected_pipeline is None:
            state.active_pipeline = None
        elif isinstance(state.active_pipeline, CloudApiAlprPipeline):
            state.active_pipeline.config = CloudApiConfig(
                provider=state.config.cloud_ocr_provider,
                endpoint_url=state.config.cloud_ocr_url,
                api_key=state.config.cloud_ocr_api_key,
                timeout_seconds=max(state.config.timeout_seconds, 10.0),
            )
        pipe = _resolve_cloud_pipeline()
        state.metrics.record_request("/v1/admin/cloud-ocr/config", 200, 0.1)
        return _build_cloud_status_response(pipe)

    @router.post("/v1/admin/cloud-ocr/test", response_model=CloudOcrTestResponse)
    async def admin_cloud_ocr_test() -> CloudOcrTestResponse:
        pipe = _resolve_cloud_pipeline()
        result = await run_in_threadpool(pipe.test_connection)
        state.metrics.record_request("/v1/admin/cloud-ocr/test", 200, 0.1)
        return CloudOcrTestResponse(result=result)

    @router.get("/v1/admin/uptime/status", response_model=UptimeStatusSnapshot)
    async def admin_uptime_status() -> UptimeStatusSnapshot:
        snap = await run_in_threadpool(state.uptime_monitor.snapshot, state.db_engine)
        state.metrics.record_request("/v1/admin/uptime/status", 200, 0.1)
        return snap

    @router.post("/v1/admin/uptime/probe", response_model=UptimeStatusSnapshot)
    async def admin_uptime_probe() -> UptimeStatusSnapshot:
        state.uptime_monitor.record_ping(
            "/v1/admin/uptime/probe",
            source="manual_probe",
            status_code=200,
        )
        snap = await run_in_threadpool(state.uptime_monitor.snapshot, state.db_engine)
        state.metrics.record_request("/v1/admin/uptime/probe", 200, 0.1)
        return snap

    return router


__all__ = ["build_operations_router"]
