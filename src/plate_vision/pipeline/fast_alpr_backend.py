import importlib
import importlib.util
import os
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.data.models import BoundingBox
from plate_vision.data.profiles import get_country_profile
from plate_vision.pipeline.postprocess import postprocess_plate_text
from plate_vision.pipeline.runner import PipelineInferenceResult, PlatePredictionResult
from plate_vision.utils.exceptions import (
    CorruptedImageError,
    InferenceTimeoutError,
    InvalidInputError,
    ModelLoadError,
)
from plate_vision.utils.storage import (
    PredictionCache,
    PredictionStorageProtocol,
    build_audit_record,
    compute_payload_sha256,
)

DEFAULT_FAST_ALPR_DETECTOR_MODEL: Final[str] = "yolo-v9-s-608-license-plate-end2end"
DEFAULT_FAST_ALPR_VIDEO_DETECTOR_MODEL: Final[str] = "yolo-v9-t-384-license-plate-end2end"
DEFAULT_FAST_ALPR_OCR_MODEL: Final[str] = "cct-s-v2-global-model"


class FastAlprConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    detector_model: str | None = Field(default=DEFAULT_FAST_ALPR_DETECTOR_MODEL)
    ocr_model: str | None = Field(default=DEFAULT_FAST_ALPR_OCR_MODEL)
    detector_conf_thresh: float = Field(default=0.25, gt=0.0, le=1.0)
    country_code: str = Field(default="TR", min_length=2)
    onnx_num_threads: int = Field(default=6, ge=0, le=64)


def _build_onnx_session_options(num_threads: int) -> Any:
    try:
        ort = importlib.import_module("onnxruntime")
    except Exception:
        return None
    opts = ort.SessionOptions()
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opts.inter_op_num_threads = 1
    if num_threads > 0:
        cpu_count = os.cpu_count() or num_threads
        opts.intra_op_num_threads = min(num_threads, max(1, cpu_count))
    return opts


def is_fast_alpr_available() -> bool:
    return (
        importlib.util.find_spec("fast_alpr") is not None
        and importlib.util.find_spec("cv2") is not None
        and importlib.util.find_spec("numpy") is not None
    )


def _extract_ocr_confidence(raw_conf: Any) -> float:
    if isinstance(raw_conf, int | float):
        return min(1.0, max(0.0, float(raw_conf)))
    if isinstance(raw_conf, Sequence) and not isinstance(raw_conf, str | bytes):
        values = [float(item) for item in raw_conf if isinstance(item, int | float)]
        if values:
            return min(1.0, max(0.0, sum(values) / float(len(values))))
    return 0.0


class FastAlprPipeline:
    def __init__(
        self,
        config: FastAlprConfig | None = None,
        *,
        max_payload_bytes: int = 10_485_760,
        timeout_seconds: float = 15.0,
        cache: PredictionCache[PipelineInferenceResult] | None = None,
        storage: PredictionStorageProtocol | None = None,
        alpr_engine: Any = None,
        image_decoder: Callable[[bytes], Any] | None = None,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self.config = config if config is not None else FastAlprConfig()
        self.profile = get_country_profile(self.config.country_code)
        self.country_code = self.profile.country_code
        self.max_payload_bytes = max_payload_bytes
        self.timeout_seconds = timeout_seconds
        self.cache = cache
        self.storage = storage
        self._alpr_engine = alpr_engine
        self._image_decoder = image_decoder
        self.clock = clock
        self._engine_lock = threading.Lock()

    def _resolve_engine(self) -> Any:
        if self._alpr_engine is not None:
            return self._alpr_engine
        with self._engine_lock:
            if self._alpr_engine is not None:
                return self._alpr_engine
            try:
                module = importlib.import_module("fast_alpr")
            except Exception as exc:
                raise ModelLoadError(
                    "fast-alpr package is not installed",
                    details={"reason": str(exc)},
                ) from exc

            kwargs: dict[str, Any] = {"detector_conf_thresh": self.config.detector_conf_thresh}
            if self.config.detector_model is not None:
                kwargs["detector_model"] = self.config.detector_model
            if self.config.ocr_model is not None:
                kwargs["ocr_model"] = self.config.ocr_model
            det_opts = _build_onnx_session_options(self.config.onnx_num_threads)
            ocr_opts = _build_onnx_session_options(self.config.onnx_num_threads)
            if det_opts is not None:
                kwargs["detector_sess_options"] = det_opts
            if ocr_opts is not None:
                kwargs["ocr_sess_options"] = ocr_opts
            try:
                self._alpr_engine = module.ALPR(**kwargs)
            except Exception as exc:
                raise ModelLoadError(
                    "Failed to initialize fast-alpr engine",
                    details={"reason": str(exc)},
                ) from exc
            return self._alpr_engine

    def _decode_bgr_image(self, image_bytes: bytes) -> tuple[Any, int, int]:
        if not image_bytes:
            raise InvalidInputError(
                "Image payload must not be empty",
                details={"payload_bytes": 0},
            )
        if len(image_bytes) > self.max_payload_bytes:
            raise InvalidInputError(
                f"Image payload size {len(image_bytes)} exceeds limit {self.max_payload_bytes}",
                details={
                    "payload_bytes": len(image_bytes),
                    "max_payload_bytes": self.max_payload_bytes,
                },
            )
        if self._image_decoder is not None:
            bgr_image = self._image_decoder(image_bytes)
        else:
            try:
                cv2 = importlib.import_module("cv2")
                np = importlib.import_module("numpy")
            except Exception as exc:
                raise ModelLoadError(
                    "fast-alpr inference requires opencv-python and numpy",
                    details={"reason": str(exc)},
                ) from exc
            buffer = np.frombuffer(image_bytes, dtype=np.uint8)
            bgr_image = cv2.imdecode(buffer, cv2.IMREAD_COLOR)

        shape = getattr(bgr_image, "shape", None)
        if (
            bgr_image is None
            or not isinstance(shape, tuple)
            or len(shape) < 2
            or int(shape[0]) < 2
            or int(shape[1]) < 2
        ):
            raise CorruptedImageError(
                "Failed to decode image payload into valid pixel buffer",
                details={"payload_bytes": len(image_bytes)},
            )
        return bgr_image, int(shape[1]), int(shape[0])

    def _check_timeout(self, start_time: float, stage: str) -> None:
        elapsed = self.clock() - start_time
        if elapsed > self.timeout_seconds:
            msg = (
                f"Inference timed out during {stage} ({elapsed:.3f}s > {self.timeout_seconds:.3f}s)"
            )
            raise InferenceTimeoutError(
                msg,
                details={
                    "stage": stage,
                    "elapsed_seconds": round(elapsed, 4),
                    "timeout_seconds": self.timeout_seconds,
                },
            )

    def _record_audit(
        self,
        image_bytes: bytes,
        result: PipelineInferenceResult,
        *,
        country_code: str,
        cached: bool,
    ) -> None:
        if self.storage is None:
            return
        record = build_audit_record(
            image_bytes,
            country_code=country_code,
            plate_texts=tuple(plate.plate_text for plate in result.plates),
            confidences=tuple(plate.combined_confidence for plate in result.plates),
            latency_ms=result.latency_ms,
            cached=cached,
        )
        self.storage.save(record)

    def predict_bytes(
        self,
        image_bytes: bytes,
        *,
        country_code: str | None = None,
    ) -> PipelineInferenceResult:
        active_profile = (
            get_country_profile(country_code) if country_code is not None else self.profile
        )
        cache_key: str | None = None
        if self.cache is not None:
            cache_key = f"{active_profile.country_code}:{compute_payload_sha256(image_bytes)}"
            cached_res = self.cache.get(cache_key)
            if cached_res is not None:
                self._record_audit(
                    image_bytes,
                    cached_res,
                    country_code=active_profile.country_code,
                    cached=True,
                )
                return cached_res

        start_time = self.clock()
        bgr_image, image_width, image_height = self._decode_bgr_image(image_bytes)
        self._check_timeout(start_time, "decode")

        engine = self._resolve_engine()
        raw_results = engine.predict(bgr_image)
        self._check_timeout(start_time, "inference")

        plates: list[PlatePredictionResult] = []
        for item in raw_results:
            detection = getattr(item, "detection", None)
            ocr = getattr(item, "ocr", None)
            if detection is None or ocr is None:
                continue
            raw_text = str(getattr(ocr, "text", "")).strip()
            if not raw_text:
                continue
            raw_box = getattr(detection, "bounding_box", None)
            if raw_box is None:
                continue

            x_min = max(0.0, min(float(image_width - 1), float(raw_box.x1)))
            y_min = max(0.0, min(float(image_height - 1), float(raw_box.y1)))
            x_max = max(x_min + 1.0, min(float(image_width), float(raw_box.x2)))
            y_max = max(y_min + 1.0, min(float(image_height), float(raw_box.y2)))

            det_conf = min(1.0, max(0.0, float(getattr(detection, "confidence", 0.0))))
            rec_conf = _extract_ocr_confidence(getattr(ocr, "confidence", 0.0))
            combined_conf = min(1.0, max(0.0, det_conf * rec_conf))

            post = postprocess_plate_text(raw_text, profile=active_profile)
            plates.append(
                PlatePredictionResult(
                    bbox=BoundingBox(
                        x_min=round(x_min, 4),
                        y_min=round(y_min, 4),
                        x_max=round(x_max, 4),
                        y_max=round(y_max, 4),
                        class_id=0,
                    ),
                    detection_confidence=round(det_conf, 6),
                    recognition_confidence=round(rec_conf, 6),
                    combined_confidence=round(combined_conf, 6),
                    raw_text=post.raw_text,
                    plate_text=post.corrected_text,
                    country_code=post.country_code,
                    is_valid_format=post.is_valid_format,
                    was_corrected=post.was_corrected,
                )
            )

        elapsed_ms = max(0.0, (self.clock() - start_time) * 1000.0)
        final_res = PipelineInferenceResult(
            plates=tuple(plates),
            image_width=image_width,
            image_height=image_height,
            latency_ms=round(elapsed_ms, 4),
        )
        if self.cache is not None and cache_key is not None:
            self.cache.put(cache_key, final_res)
        self._record_audit(
            image_bytes,
            final_res,
            country_code=active_profile.country_code,
            cached=False,
        )
        return final_res


__all__ = [
    "DEFAULT_FAST_ALPR_DETECTOR_MODEL",
    "DEFAULT_FAST_ALPR_OCR_MODEL",
    "DEFAULT_FAST_ALPR_VIDEO_DETECTOR_MODEL",
    "FastAlprConfig",
    "FastAlprPipeline",
    "is_fast_alpr_available",
]
