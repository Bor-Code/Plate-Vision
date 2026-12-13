import threading
from collections import Counter

from pydantic import BaseModel, ConfigDict, Field


def _escape_prometheus_label(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
    )


class MetricsSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    requests_total: int = Field(ge=0)
    errors_total: int = Field(ge=0)
    plates_detected_total: int = Field(ge=0)
    latency_sum_ms: float = Field(ge=0.0)
    latency_count: int = Field(ge=0)


class PrometheusMetricsRegistry:
    def __init__(self, *, max_route_labels: int = 200) -> None:
        self._max_route_labels = max(1, max_route_labels)
        self._lock = threading.Lock()
        self._requests_by_route: Counter[tuple[str, int]] = Counter()
        self._errors_by_code: Counter[str] = Counter()
        self._plates_detected_total = 0
        self._latency_buckets_ms: tuple[float, ...] = (
            5.0,
            10.0,
            25.0,
            50.0,
            100.0,
            250.0,
            500.0,
            1000.0,
        )
        self._bucket_counts: dict[float, int] = dict.fromkeys(self._latency_buckets_ms, 0)
        self._latency_inf_count = 0
        self._latency_sum_ms = 0.0

    def record_request(
        self,
        route: str,
        status_code: int,
        latency_ms: float,
        plates_detected: int = 0,
    ) -> None:
        with self._lock:
            key = (route, status_code)
            if (
                key not in self._requests_by_route
                and len(self._requests_by_route) >= self._max_route_labels
            ):
                key = ("__other__", status_code)
            self._requests_by_route[key] += 1
            self._plates_detected_total += max(0, plates_detected)
            clamped_ms = max(0.0, latency_ms)
            self._latency_sum_ms += clamped_ms
            self._latency_inf_count += 1
            for bound in self._latency_buckets_ms:
                if clamped_ms <= bound:
                    self._bucket_counts[bound] += 1

    def record_error(self, error_code: str) -> None:
        with self._lock:
            self._errors_by_code[error_code] += 1

    def snapshot(self) -> MetricsSnapshot:
        with self._lock:
            return MetricsSnapshot(
                requests_total=sum(self._requests_by_route.values()),
                errors_total=sum(self._errors_by_code.values()),
                plates_detected_total=self._plates_detected_total,
                latency_sum_ms=round(self._latency_sum_ms, 4),
                latency_count=self._latency_inf_count,
            )

    def render_prometheus_text(self) -> str:
        with self._lock:
            lines: list[str] = [
                "# HELP plate_vision_http_requests_total Total HTTP requests by route and status.",
                "# TYPE plate_vision_http_requests_total counter",
            ]
            for (route, status), count in sorted(self._requests_by_route.items()):
                escaped_route = _escape_prometheus_label(route)
                metric_line = (
                    f'plate_vision_http_requests_total{{route="{escaped_route}",'
                    f'status="{status}"}} {count}'
                )
                lines.append(metric_line)
            lines.extend(
                [
                    "# HELP plate_vision_errors_total Total domain and middleware errors.",
                    "# TYPE plate_vision_errors_total counter",
                ]
            )
            for error_code, count in sorted(self._errors_by_code.items()):
                escaped_code = _escape_prometheus_label(error_code)
                lines.append(
                    f'plate_vision_errors_total{{error_code="{escaped_code}"}} {count}'
                )
            lines.extend(
                [
                    "# HELP plate_vision_plates_detected_total Total license plates detected.",
                    "# TYPE plate_vision_plates_detected_total counter",
                    f"plate_vision_plates_detected_total {self._plates_detected_total}",
                    "# HELP plate_vision_inference_latency_ms Inference latency histogram (ms).",
                    "# TYPE plate_vision_inference_latency_ms histogram",
                ]
            )
            for bound in self._latency_buckets_ms:
                lines.append(
                    f'plate_vision_inference_latency_ms_bucket{{le="{bound}"}} '
                    f"{self._bucket_counts[bound]}"
                )
            lines.append(
                f'plate_vision_inference_latency_ms_bucket{{le="+Inf"}} {self._latency_inf_count}'
            )
            lines.append(f"plate_vision_inference_latency_ms_sum {self._latency_sum_ms:.4f}")
            lines.append(f"plate_vision_inference_latency_ms_count {self._latency_inf_count}")
            return "\n".join(lines) + "\n"


__all__ = [
    "MetricsSnapshot",
    "PrometheusMetricsRegistry",
]
