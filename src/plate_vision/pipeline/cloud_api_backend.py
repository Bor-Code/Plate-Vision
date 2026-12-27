from __future__ import annotations

import base64
import json
import re
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.data.models import BoundingBox
from plate_vision.data.profiles import get_country_profile
from plate_vision.pipeline.postprocess import postprocess_plate_text
from plate_vision.pipeline.runner import PipelineInferenceResult, PlatePredictionResult
from plate_vision.utils.exceptions import InvalidInputError, ModelLoadError
from plate_vision.utils.storage import (
    PredictionCache,
    PredictionStorageProtocol,
    build_audit_record,
    compute_payload_sha256,
)

if TYPE_CHECKING:
    from collections.abc import Callable

CloudApiProvider = Literal["plate_recognizer", "ocr_space", "generic"]

DEFAULT_PLATE_RECOGNIZER_URL = "https://api.platerecognizer.com/v1/plate-reader/"
DEFAULT_OCR_SPACE_URL = "https://api.ocr.space/parse/image"
_PLATE_TOKEN_PATTERN = re.compile(r"[A-Z0-9]{2,3}[-\s]?[A-Z0-9]{1,4}[-\s]?[A-Z0-9]{2,4}")
_PROBE_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


class CloudApiConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: CloudApiProvider = "plate_recognizer"
    endpoint_url: str | None = None
    api_key: str | None = None
    timeout_seconds: float = Field(default=10.0, gt=0.0)
    default_country_code: str = Field(default="TR", min_length=2)


class CloudApiStats(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: CloudApiProvider
    endpoint_url: str
    has_api_key: bool
    total_requests: int = Field(ge=0)
    successful_requests: int = Field(ge=0)
    failed_requests: int = Field(ge=0)
    total_plates_detected: int = Field(ge=0)
    last_latency_ms: float | None = None
    avg_latency_ms: float = Field(default=0.0, ge=0.0)
    last_status_code: int | None = None
    last_error: str | None = None
    last_request_epoch_ms: int | None = None


class CloudApiTestResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ok: bool
    provider: CloudApiProvider
    endpoint_url: str
    status_code: int | None = None
    latency_ms: float = Field(ge=0.0)
    plates_detected: int = Field(default=0, ge=0)
    detail: str


def _urllib_transport(
    url: str,
    headers: dict[str, str],
    body: bytes,
    timeout_seconds: float,
) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            return int(getattr(resp, "status", 200)), bytes(resp.read())
    except urllib.error.HTTPError as exc:
        err_body = exc.read()
        return int(exc.code), bytes(err_body)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ModelLoadError(
            f"Cloud OCR transport failed: {exc}",
            details={"url": url, "reason": str(exc)},
        ) from exc


def _sniff_image_dimensions(image_bytes: bytes) -> tuple[int, int]:
    if len(image_bytes) >= 24 and image_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        width, height = struct.unpack(">II", image_bytes[16:24])
        if width > 0 and height > 0:
            return int(width), int(height)
    return 640, 480


class CloudApiAlprPipeline:
    """Low-RAM remote OCR/ALPR inference backend implementing PlatePipelineProtocol."""

    def __init__(
        self,
        config: CloudApiConfig | None = None,
        *,
        max_payload_bytes: int = 10_485_760,
        cache: PredictionCache[PipelineInferenceResult] | None = None,
        storage: PredictionStorageProtocol | None = None,
        transport: Callable[[str, dict[str, str], bytes, float], tuple[int, bytes]] | None = None,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self.config = config if config is not None else CloudApiConfig()
        self.profile = get_country_profile(self.config.default_country_code)
        self.country_code = self.profile.country_code
        self.max_payload_bytes = max_payload_bytes
        self.cache = cache
        self.storage = storage
        self.transport = transport if transport is not None else _urllib_transport
        self.clock = clock
        self._stats_lock = threading.Lock()
        self._total_requests = 0
        self._successful_requests = 0
        self._failed_requests = 0
        self._total_plates_detected = 0
        self._total_latency_ms = 0.0
        self._last_latency_ms: float | None = None
        self._last_status_code: int | None = None
        self._last_error: str | None = None
        self._last_request_epoch_ms: int | None = None

    def _safe_endpoint_display(self) -> str:
        try:
            return self._resolve_endpoint()
        except ModelLoadError:
            return ""

    def _record_stats(
        self,
        *,
        success: bool,
        latency_ms: float,
        status_code: int | None,
        plates_detected: int,
        error: str | None,
    ) -> None:
        now_ms = int(time.time() * 1000)
        rounded_latency = round(max(0.0, latency_ms), 4)
        with self._stats_lock:
            self._total_requests += 1
            self._total_latency_ms += rounded_latency
            self._last_latency_ms = rounded_latency
            self._last_status_code = status_code
            self._last_request_epoch_ms = now_ms
            if success:
                self._successful_requests += 1
                self._total_plates_detected += max(0, plates_detected)
                self._last_error = None
            else:
                self._failed_requests += 1
                self._last_error = error

    def get_stats(self) -> CloudApiStats:
        with self._stats_lock:
            total = self._total_requests
            avg_ms = round(self._total_latency_ms / total, 4) if total > 0 else 0.0
            return CloudApiStats(
                provider=self.config.provider,
                endpoint_url=self._safe_endpoint_display(),
                has_api_key=bool((self.config.api_key or "").strip()),
                total_requests=total,
                successful_requests=self._successful_requests,
                failed_requests=self._failed_requests,
                total_plates_detected=self._total_plates_detected,
                last_latency_ms=self._last_latency_ms,
                avg_latency_ms=avg_ms,
                last_status_code=self._last_status_code,
                last_error=self._last_error,
                last_request_epoch_ms=self._last_request_epoch_ms,
            )

    def test_connection(self) -> CloudApiTestResult:
        endpoint = self._safe_endpoint_display()
        start_time = self.clock()
        try:
            url, headers, body = self._build_request(_PROBE_PNG_BYTES, self.country_code)
            status_code, resp_bytes = self.transport(
                url, headers, body, self.config.timeout_seconds
            )
        except ModelLoadError as exc:
            elapsed_ms = max(0.0, (self.clock() - start_time) * 1000.0)
            self._record_stats(
                success=False,
                latency_ms=elapsed_ms,
                status_code=None,
                plates_detected=0,
                error=exc.message,
            )
            return CloudApiTestResult(
                ok=False,
                provider=self.config.provider,
                endpoint_url=endpoint,
                status_code=None,
                latency_ms=round(elapsed_ms, 4),
                plates_detected=0,
                detail=exc.message,
            )

        elapsed_ms = max(0.0, (self.clock() - start_time) * 1000.0)
        if status_code >= 400:
            err_msg = f"Cloud OCR API returned HTTP {status_code}"
            self._record_stats(
                success=False,
                latency_ms=elapsed_ms,
                status_code=status_code,
                plates_detected=0,
                error=err_msg,
            )
            return CloudApiTestResult(
                ok=False,
                provider=self.config.provider,
                endpoint_url=endpoint,
                status_code=status_code,
                latency_ms=round(elapsed_ms, 4),
                plates_detected=0,
                detail=err_msg,
            )

        try:
            raw_json = json.loads(resp_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            err_msg = f"Invalid JSON from Cloud OCR API: {exc}"
            self._record_stats(
                success=False,
                latency_ms=elapsed_ms,
                status_code=status_code,
                plates_detected=0,
                error=err_msg,
            )
            return CloudApiTestResult(
                ok=False,
                provider=self.config.provider,
                endpoint_url=endpoint,
                status_code=status_code,
                latency_ms=round(elapsed_ms, 4),
                plates_detected=0,
                detail=err_msg,
            )

        plates = self._parse_response(
            raw_json if isinstance(raw_json, dict) else {},
            image_width=1,
            image_height=1,
            active_profile=self.profile,
        )
        self._record_stats(
            success=True,
            latency_ms=elapsed_ms,
            status_code=status_code,
            plates_detected=len(plates),
            error=None,
        )
        return CloudApiTestResult(
            ok=True,
            provider=self.config.provider,
            endpoint_url=endpoint,
            status_code=status_code,
            latency_ms=round(elapsed_ms, 4),
            plates_detected=len(plates),
            detail=f"Connected to {self.config.provider} (HTTP {status_code})",
        )

    def _resolve_endpoint(self) -> str:
        if self.config.endpoint_url and self.config.endpoint_url.strip():
            return self.config.endpoint_url.strip()
        if self.config.provider == "plate_recognizer":
            return DEFAULT_PLATE_RECOGNIZER_URL
        if self.config.provider == "ocr_space":
            return DEFAULT_OCR_SPACE_URL
        raise ModelLoadError(
            "Cloud OCR provider 'generic' requires cloud_ocr_url / endpoint_url",
            details={"provider": self.config.provider},
        )

    def _record_audit(
        self,
        payload_bytes: bytes,
        result: PipelineInferenceResult,
        *,
        country_code: str,
        cached: bool,
    ) -> None:
        if self.storage is None:
            return
        record = build_audit_record(
            payload_bytes,
            country_code=country_code,
            plate_texts=tuple(p.plate_text for p in result.plates),
            confidences=tuple(p.combined_confidence for p in result.plates),
            latency_ms=result.latency_ms,
            cached=cached,
        )
        self.storage.save(record)

    def _build_request(
        self,
        image_bytes: bytes,
        country_code: str,
    ) -> tuple[str, dict[str, str], bytes]:
        url = self._resolve_endpoint()
        api_key = (self.config.api_key or "").strip()
        if self.config.provider == "plate_recognizer":
            if not api_key:
                raise ModelLoadError("PLATE_VISION_CLOUD_OCR_API_KEY is required")
            boundary = f"----PlateVisionBoundary{uuid.uuid4().hex}"
            parts = [
                f"--{boundary}\r\n".encode("ascii"),
                b'Content-Disposition: form-data; name="upload"; filename="plate.jpg"\r\n',
                b"Content-Type: application/octet-stream\r\n\r\n",
                image_bytes,
                b"\r\n",
                f"--{boundary}\r\n".encode("ascii"),
                b'Content-Disposition: form-data; name="regions"\r\n\r\n',
                country_code.lower().encode("ascii"),
                f"\r\n--{boundary}--\r\n".encode("ascii"),
            ]
            body = b"".join(parts)
            headers = {
                "Authorization": f"Token {api_key}",
                "Content-Type": f"multipart/form-data; boundary={boundary}",
            }
            return url, headers, body

        if self.config.provider == "ocr_space":
            if not api_key:
                raise ModelLoadError("PLATE_VISION_CLOUD_OCR_API_KEY is required for ocr_space")
            b64_img = base64.b64encode(image_bytes).decode("ascii")
            form = urllib.parse.urlencode(
                {
                    "apikey": api_key,
                    "base64Image": f"data:image/png;base64,{b64_img}",
                    "language": "eng",
                    "OCREngine": "2",
                    "scale": "true",
                }
            ).encode("utf-8")
            return url, {"Content-Type": "application/x-www-form-urlencoded"}, form

        payload = json.dumps(
            {
                "image_base64": base64.b64encode(image_bytes).decode("ascii"),
                "country_code": country_code,
            }
        ).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        return url, headers, payload

    def _parse_response(
        self,
        raw_json: dict[str, Any],
        *,
        image_width: int,
        image_height: int,
        active_profile: Any,
    ) -> tuple[PlatePredictionResult, ...]:
        plates: list[PlatePredictionResult] = []
        if self.config.provider == "plate_recognizer":
            for item in raw_json.get("results") or ():
                raw_text = str(item.get("plate", "")).strip()
                if not raw_text:
                    continue
                score = min(1.0, max(0.0, float(item.get("score", 0.85))))
                box_raw = item.get("box") or {}
                x_min = max(0.0, min(float(image_width - 1), float(box_raw.get("xmin", 10.0))))
                y_min = max(0.0, min(float(image_height - 1), float(box_raw.get("ymin", 10.0))))
                x_max = max(x_min + 1.0, min(float(image_width), float(box_raw.get("xmax", 120.0))))
                y_max = max(y_min + 1.0, min(float(image_height), float(box_raw.get("ymax", 48.0))))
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
                        detection_confidence=round(score, 6),
                        recognition_confidence=round(score, 6),
                        combined_confidence=round(score, 6),
                        raw_text=post.raw_text,
                        plate_text=post.corrected_text,
                        country_code=post.country_code,
                        is_valid_format=post.is_valid_format,
                        was_corrected=post.was_corrected,
                    )
                )
            return tuple(plates)

        if self.config.provider == "ocr_space":
            parsed_results = raw_json.get("ParsedResults") or ()
            seen: set[str] = set()
            candidates: list[PlatePredictionResult] = []
            for res in parsed_results:
                text = str(res.get("ParsedText", "")).upper()
                for token in _PLATE_TOKEN_PATTERN.findall(text):
                    compact = re.sub(r"[\s-]+", "", token)
                    if (
                        len(compact) < 5
                        or compact in seen
                        or not any(ch.isdigit() for ch in compact)
                        or not any(ch.isalpha() for ch in compact)
                    ):
                        continue
                    seen.add(compact)
                    post = postprocess_plate_text(compact, profile=active_profile)
                    score = 0.85 if post.is_valid_format else 0.65
                    candidates.append(
                        PlatePredictionResult(
                            bbox=BoundingBox(
                                x_min=10.0,
                                y_min=10.0,
                                x_max=float(max(60, image_width - 10)),
                                y_max=float(max(40, image_height // 3)),
                                class_id=0,
                            ),
                            detection_confidence=score,
                            recognition_confidence=score,
                            combined_confidence=score,
                            raw_text=post.raw_text,
                            plate_text=post.corrected_text,
                            country_code=post.country_code,
                            is_valid_format=post.is_valid_format,
                            was_corrected=post.was_corrected,
                        )
                    )
            candidates.sort(key=lambda item: (not item.is_valid_format, -item.combined_confidence))
            return tuple(candidates)

        for item in raw_json.get("plates") or ():
            raw_text = str(item.get("plate_text") or item.get("text") or "").strip()
            if not raw_text:
                continue
            score = min(1.0, max(0.0, float(item.get("confidence", item.get("score", 0.9)))))
            post = postprocess_plate_text(raw_text, profile=active_profile)
            x1 = float(item.get("xmin", 10.0))
            y1 = float(item.get("ymin", 10.0))
            x2 = max(x1 + 1.0, float(item.get("xmax", 140.0)))
            y2 = max(y1 + 1.0, float(item.get("ymax", 50.0)))
            plates.append(
                PlatePredictionResult(
                    bbox=BoundingBox(
                        x_min=x1,
                        y_min=y1,
                        x_max=min(float(image_width), x2),
                        y_max=min(float(image_height), y2),
                        class_id=0,
                    ),
                    detection_confidence=score,
                    recognition_confidence=score,
                    combined_confidence=score,
                    raw_text=post.raw_text,
                    plate_text=post.corrected_text,
                    country_code=post.country_code,
                    is_valid_format=post.is_valid_format,
                    was_corrected=post.was_corrected,
                )
            )
        return tuple(plates)

    def predict_bytes(
        self,
        image_bytes: bytes,
        *,
        country_code: str | None = None,
    ) -> PipelineInferenceResult:
        if not image_bytes:
            raise InvalidInputError("Image payload must not be empty")
        if len(image_bytes) > self.max_payload_bytes:
            raise InvalidInputError(
                f"Payload size {len(image_bytes)} exceeds limit {self.max_payload_bytes}",
                details={"payload_bytes": len(image_bytes), "limit": self.max_payload_bytes},
            )

        active_profile = (
            get_country_profile(country_code) if country_code is not None else self.profile
        )
        cache_key: str | None = None
        if self.cache is not None:
            cache_key = f"{compute_payload_sha256(image_bytes)}:{active_profile.country_code}"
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
        image_width, image_height = _sniff_image_dimensions(image_bytes)
        try:
            url, headers, body = self._build_request(image_bytes, active_profile.country_code)
            status_code, resp_bytes = self.transport(
                url, headers, body, self.config.timeout_seconds
            )
        except ModelLoadError as exc:
            elapsed_ms = max(0.0, (self.clock() - start_time) * 1000.0)
            self._record_stats(
                success=False,
                latency_ms=elapsed_ms,
                status_code=None,
                plates_detected=0,
                error=exc.message,
            )
            raise
        if status_code >= 400:
            elapsed_ms = max(0.0, (self.clock() - start_time) * 1000.0)
            err_msg = f"Cloud OCR API returned HTTP {status_code}"
            self._record_stats(
                success=False,
                latency_ms=elapsed_ms,
                status_code=status_code,
                plates_detected=0,
                error=err_msg,
            )
            raise ModelLoadError(
                err_msg,
                details={"provider": self.config.provider, "status_code": status_code},
            )
        try:
            raw_json = json.loads(resp_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            elapsed_ms = max(0.0, (self.clock() - start_time) * 1000.0)
            err_msg = f"Invalid JSON from Cloud OCR API: {exc}"
            self._record_stats(
                success=False,
                latency_ms=elapsed_ms,
                status_code=status_code,
                plates_detected=0,
                error=err_msg,
            )
            raise ModelLoadError(
                err_msg,
                details={"provider": self.config.provider},
            ) from exc

        plates = self._parse_response(
            raw_json if isinstance(raw_json, dict) else {},
            image_width=image_width,
            image_height=image_height,
            active_profile=active_profile,
        )
        elapsed_ms = max(0.0, (self.clock() - start_time) * 1000.0)
        self._record_stats(
            success=True,
            latency_ms=elapsed_ms,
            status_code=status_code,
            plates_detected=len(plates),
            error=None,
        )
        final_res = PipelineInferenceResult(
            plates=plates,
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
    "DEFAULT_OCR_SPACE_URL",
    "DEFAULT_PLATE_RECOGNIZER_URL",
    "CloudApiAlprPipeline",
    "CloudApiConfig",
    "CloudApiProvider",
    "CloudApiStats",
    "CloudApiTestResult",
]
