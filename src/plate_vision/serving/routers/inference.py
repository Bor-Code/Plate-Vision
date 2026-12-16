import base64
import time

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from plate_vision.pipeline.privacy import RedactionConfig, redact_image_bytes
from plate_vision.pipeline.quality import ImageQualityReport, assess_image_bytes_quality
from plate_vision.pipeline.runner import PipelineInferenceResult
from plate_vision.serving.schemas import (
    AnnotatedPredictRequest,
    AnnotatedPredictResponse,
    BatchPredictRequest,
    BatchPredictResponse,
    ImageQualityAssessRequest,
    PrivacyRedactRequest,
    PrivacyRedactResponse,
    SinglePredictRequest,
    VideoAnalyticsPredictRequest,
    VideoAnalyticsPredictResponse,
    VideoPredictRequest,
)
from plate_vision.serving.state import (
    ServingState,
    decode_base64_payload,
    filter_video_frame_plates,
    predict_bytes_with_optional_country,
)
from plate_vision.utils.exceptions import InvalidInputError
from plate_vision.video.analytics import CalibrationZone, VideoTrafficAnalyzer
from plate_vision.video.annotator import AnnotatedFrameConfig, annotate_frame_bytes
from plate_vision.video.processor import VideoStreamProcessor, VideoStreamSummary


def build_inference_router(state: ServingState) -> APIRouter:
    router = APIRouter()

    def _run_single(
        raw_bytes: bytes,
        country_code: str | None,
        route: str,
    ) -> PipelineInferenceResult:
        runner = state.resolve_pipeline()
        result, cached = predict_bytes_with_optional_country(runner, raw_bytes, country_code)
        state.persist_audit_if_needed(
            runner=runner,
            raw_bytes=raw_bytes,
            result=result,
            country_code=country_code,
            cached=cached,
        )
        state.dispatch_watchlist_webhooks(result, route=route)
        if result.plates:
            top = result.plates[0]
            pct = round(top.combined_confidence * 100)
            state.event_hub.publish(
                event_type="scan",
                plate_text=top.plate_text,
                country_code=top.country_code,
                summary=f"{top.plate_text} tespit edildi ({pct}%)",
                severity="ok",
            )
            state.plugins.dispatch(
                "plate_detected",
                {
                    "plate_text": top.plate_text,
                    "country_code": top.country_code,
                    "confidence": top.combined_confidence,
                    "route": route,
                },
            )
        state.capture_active_learning(raw_bytes, result)
        state.record_shadow_comparison(raw_bytes, result)
        return result

    @router.post("/v1/predict", response_model=PipelineInferenceResult)
    async def predict_single_json(
        payload: SinglePredictRequest,
    ) -> PipelineInferenceResult:
        raw_bytes = decode_base64_payload(
            payload.image_base64,
            payload.mime_type,
            state.config,
        )
        result = await run_in_threadpool(
            _run_single,
            raw_bytes,
            payload.country_code,
            "/v1/predict",
        )
        state.metrics.record_request(
            route="/v1/predict",
            status_code=200,
            latency_ms=result.latency_ms,
            plates_detected=len(result.plates),
        )
        return result

    @router.post("/v1/predict/frame", response_model=PipelineInferenceResult)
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
        if len(raw_bytes) > state.config.max_payload_bytes:
            raise InvalidInputError(
                f"Payload size {len(raw_bytes)} exceeds limit {state.config.max_payload_bytes}",
                details={
                    "payload_bytes": len(raw_bytes),
                    "max_payload_bytes": state.config.max_payload_bytes,
                },
            )

        def _run_frame() -> PipelineInferenceResult:
            runner = state.resolve_video_frame_pipeline(fast_mode=fast_mode)
            raw_result, _ = predict_bytes_with_optional_country(runner, raw_bytes, country_code)
            filtered_plates = filter_video_frame_plates(
                raw_result.plates,
                image_width=raw_result.image_width,
                image_height=raw_result.image_height,
                min_confidence=min_confidence,
                min_detector_confidence=min_detector_confidence,
                min_plate_width=min_plate_width,
                min_plate_height=min_plate_height,
                min_plate_length=min_plate_length,
            )
            return PipelineInferenceResult(
                plates=filtered_plates,
                image_width=raw_result.image_width,
                image_height=raw_result.image_height,
                latency_ms=raw_result.latency_ms,
            )

        filtered_result = await run_in_threadpool(_run_frame)
        state.metrics.record_request(
            route="/v1/predict/frame",
            status_code=200,
            latency_ms=filtered_result.latency_ms,
            plates_detected=len(filtered_result.plates),
        )
        return filtered_result

    @router.post("/v1/predict/annotated", response_model=AnnotatedPredictResponse)
    async def predict_annotated(
        payload: AnnotatedPredictRequest,
    ) -> AnnotatedPredictResponse:
        start = time.perf_counter()
        raw_bytes = decode_base64_payload(
            payload.image_base64,
            payload.mime_type,
            state.config,
        )

        def _run_annotated() -> tuple[PipelineInferenceResult, bytes]:
            runner = state.resolve_pipeline()
            result, cached = predict_bytes_with_optional_country(
                runner,
                raw_bytes,
                payload.country_code,
            )
            state.persist_audit_if_needed(
                runner=runner,
                raw_bytes=raw_bytes,
                result=result,
                country_code=payload.country_code,
                cached=cached,
            )
            state.dispatch_watchlist_webhooks(result, route="/v1/predict/annotated")
            state.capture_active_learning(raw_bytes, result)
            annotated_png = annotate_frame_bytes(
                raw_bytes,
                result.plates,
                config=AnnotatedFrameConfig(
                    line_thickness=payload.line_thickness,
                    draw_label=payload.draw_label,
                ),
            )
            return result, annotated_png

        result, annotated_png = await run_in_threadpool(_run_annotated)
        encoded = base64.b64encode(annotated_png).decode("ascii")
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request(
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

    @router.post("/v1/quality/assess", response_model=ImageQualityReport)
    async def assess_quality_endpoint(
        payload: ImageQualityAssessRequest,
    ) -> ImageQualityReport:
        start = time.perf_counter()
        raw_bytes = decode_base64_payload(
            payload.image_base64,
            payload.mime_type,
            state.config,
        )
        report = await run_in_threadpool(
            assess_image_bytes_quality,
            raw_bytes,
            thresholds=payload.thresholds,
        )
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request(
            route="/v1/quality/assess",
            status_code=200,
            latency_ms=elapsed_ms,
        )
        return report

    @router.post("/v1/privacy/redact", response_model=PrivacyRedactResponse)
    async def redact_plate_privacy(
        payload: PrivacyRedactRequest,
    ) -> PrivacyRedactResponse:
        start = time.perf_counter()
        raw_bytes = decode_base64_payload(
            payload.image_base64,
            payload.mime_type,
            state.config,
        )

        def _run_redact() -> tuple[PipelineInferenceResult, bytes]:
            runner = state.resolve_pipeline()
            result, cached = predict_bytes_with_optional_country(
                runner,
                raw_bytes,
                payload.country_code,
            )
            state.persist_audit_if_needed(
                runner=runner,
                raw_bytes=raw_bytes,
                result=result,
                country_code=payload.country_code,
                cached=cached,
            )
            state.dispatch_watchlist_webhooks(result, route="/v1/privacy/redact")
            state.capture_active_learning(raw_bytes, result)
            redacted_png = redact_image_bytes(
                raw_bytes,
                [plate.bbox for plate in result.plates],
                config=RedactionConfig(
                    mode=payload.mode,
                    block_size=payload.block_size,
                    fill_value=payload.fill_value,
                ),
            )
            return result, redacted_png

        result, redacted_png = await run_in_threadpool(_run_redact)
        encoded = base64.b64encode(redacted_png).decode("ascii")
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request(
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

    @router.post("/v1/predict/upload", response_model=PipelineInferenceResult)
    async def predict_single_upload(
        request: Request,
    ) -> PipelineInferenceResult:
        raw_ct = request.headers.get("content-type", "application/octet-stream")
        content_type = raw_ct.split(";")[0].strip().lower()
        if content_type not in state.config.allowed_mime_types:
            raise InvalidInputError(
                f"Unsupported upload MIME type: {content_type}",
                details={
                    "mime_type": content_type,
                    "allowed_mime_types": list(state.config.allowed_mime_types),
                },
            )
        raw_bytes = await request.body()
        if not raw_bytes:
            raise InvalidInputError("Uploaded file is empty")
        if len(raw_bytes) > state.config.max_payload_bytes:
            raise InvalidInputError(
                f"Uploaded file size {len(raw_bytes)} exceeds limit "
                f"{state.config.max_payload_bytes}",
                details={
                    "payload_bytes": len(raw_bytes),
                    "max_payload_bytes": state.config.max_payload_bytes,
                },
            )
        result = await run_in_threadpool(_run_single, raw_bytes, None, "/v1/predict/upload")
        state.metrics.record_request(
            route="/v1/predict/upload",
            status_code=200,
            latency_ms=result.latency_ms,
            plates_detected=len(result.plates),
        )
        return result

    @router.post("/v1/predict/batch", response_model=BatchPredictResponse)
    async def predict_batch(
        payload: BatchPredictRequest,
    ) -> BatchPredictResponse:
        if len(payload.items) > state.config.max_batch_size:
            raise InvalidInputError(
                f"Batch size {len(payload.items)} exceeds limit {state.config.max_batch_size}",
                details={
                    "batch_size": len(payload.items),
                    "max_batch_size": state.config.max_batch_size,
                },
            )
        start = time.perf_counter()
        decoded_items = [
            (
                decode_base64_payload(item.image_base64, item.mime_type, state.config),
                item.country_code,
            )
            for item in payload.items
        ]

        def _run_batch() -> tuple[list[PipelineInferenceResult], int]:
            runner = state.resolve_pipeline()
            results: list[PipelineInferenceResult] = []
            total_plates = 0
            for raw_bytes, country_code in decoded_items:
                res, cached = predict_bytes_with_optional_country(runner, raw_bytes, country_code)
                state.persist_audit_if_needed(
                    runner=runner,
                    raw_bytes=raw_bytes,
                    result=res,
                    country_code=country_code,
                    cached=cached,
                )
                state.dispatch_watchlist_webhooks(res, route="/v1/predict/batch")
                if res.plates:
                    top = res.plates[0]
                    pct = round(top.combined_confidence * 100)
                    state.event_hub.publish(
                        event_type="scan",
                        plate_text=top.plate_text,
                        country_code=top.country_code,
                        summary=f"{top.plate_text} tespit edildi ({pct}%)",
                        severity="ok",
                    )
                    state.plugins.dispatch(
                        "plate_detected",
                        {
                            "plate_text": top.plate_text,
                            "country_code": top.country_code,
                            "confidence": top.combined_confidence,
                            "route": "/v1/predict/batch",
                        },
                    )
                state.capture_active_learning(raw_bytes, res)
                results.append(res)
                total_plates += len(res.plates)
            return results, total_plates

        results, total_plates = await run_in_threadpool(_run_batch)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request(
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

    @router.post("/v1/predict/video", response_model=VideoStreamSummary)
    async def predict_video(
        payload: VideoPredictRequest,
    ) -> VideoStreamSummary:
        frame_inputs = state.decode_video_frames(payload.frames, payload.fps)
        start = time.perf_counter()

        def _run_video() -> VideoStreamSummary:
            runner = state.resolve_pipeline()
            return VideoStreamProcessor(pipeline=runner).process_stream(frame_inputs)

        summary = await run_in_threadpool(_run_video)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request(
            route="/v1/predict/video",
            status_code=200,
            latency_ms=elapsed_ms,
            plates_detected=summary.unique_tracks,
        )
        return summary

    @router.post("/v1/predict/video/analytics", response_model=VideoAnalyticsPredictResponse)
    async def predict_video_analytics(
        payload: VideoAnalyticsPredictRequest,
    ) -> VideoAnalyticsPredictResponse:
        frame_inputs = state.decode_video_frames(payload.frames, payload.fps)
        start = time.perf_counter()

        def _run_video_analytics() -> VideoAnalyticsPredictResponse:
            runner = state.resolve_pipeline()
            summary = VideoStreamProcessor(pipeline=runner).process_stream(frame_inputs)
            analyzer = VideoTrafficAnalyzer(
                zone=CalibrationZone(
                    pixels_per_meter=payload.pixels_per_meter,
                    speed_limit_kmh=payload.speed_limit_kmh,
                )
            )
            report = analyzer.analyze(summary)
            return VideoAnalyticsPredictResponse(
                stream_summary=summary,
                analytics=report,
            )

        response = await run_in_threadpool(_run_video_analytics)
        elapsed_ms = max(0.0, (time.perf_counter() - start) * 1000.0)
        state.metrics.record_request(
            route="/v1/predict/video/analytics",
            status_code=200,
            latency_ms=elapsed_ms,
            plates_detected=response.analytics.total_vehicles,
        )
        return response

    return router


__all__ = ["build_inference_router"]
