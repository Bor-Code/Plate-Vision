import math
from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.data.models import BoundingBox
from plate_vision.detection.metrics import compute_iou
from plate_vision.pipeline.runner import PlatePredictionResult


class TrackState(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    track_id: int = Field(ge=1)
    bbox: BoundingBox
    hits: int = Field(ge=1)
    age: int = Field(ge=1)
    missed_frames: int = Field(ge=0)
    last_frame_index: int = Field(ge=0)


class TrackedPlateDetection(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    track_id: int = Field(ge=1)
    frame_index: int = Field(ge=0)
    prediction: PlatePredictionResult
    track_hits: int = Field(ge=1)


class MultiObjectTrackerProtocol(Protocol):
    def update(
        self,
        frame_index: int,
        predictions: Sequence[PlatePredictionResult],
    ) -> tuple[TrackedPlateDetection, ...]: ...

    def active_tracks(self) -> tuple[TrackState, ...]: ...


def _predict_bbox(
    bbox: BoundingBox,
    velocity: tuple[float, float],
    steps: int,
) -> BoundingBox:
    dx = velocity[0] * float(steps)
    dy = velocity[1] * float(steps)
    width = bbox.x_max - bbox.x_min
    height = bbox.y_max - bbox.y_min
    x_min = max(0.0, bbox.x_min + dx)
    y_min = max(0.0, bbox.y_min + dy)
    return BoundingBox(
        x_min=round(x_min, 4),
        y_min=round(y_min, 4),
        x_max=round(x_min + max(1.0, width), 4),
        y_max=round(y_min + max(1.0, height), 4),
        class_id=bbox.class_id,
    )


def _center_distance_ratio(a: BoundingBox, b: BoundingBox) -> tuple[float, float]:
    ax = (a.x_min + a.x_max) * 0.5
    ay = (a.y_min + a.y_max) * 0.5
    bx = (b.x_min + b.x_max) * 0.5
    by = (b.y_min + b.y_max) * 0.5
    dist = math.hypot(ax - bx, ay - by)
    diag_a = math.hypot(a.x_max - a.x_min, a.y_max - a.y_min)
    diag_b = math.hypot(b.x_max - b.x_min, b.y_max - b.y_min)
    avg_diag = max(1.0, (diag_a + diag_b) * 0.5)
    area_a = max(1.0, a.width * a.height)
    area_b = max(1.0, b.width * b.height)
    area_ratio = max(area_a, area_b) / min(area_a, area_b)
    return (dist / avg_diag, area_ratio)


class PlateTracker:
    def __init__(
        self,
        *,
        iou_threshold: float = 0.30,
        max_missed_frames: int = 5,
        smoothing_alpha: float = 0.70,
        max_center_distance_ratio: float = 1.6,
    ) -> None:
        if not 0.0 < iou_threshold <= 1.0:
            msg = "iou_threshold must be in (0.0, 1.0]"
            raise ValueError(msg)
        if max_missed_frames < 0:
            msg = "max_missed_frames must be >= 0"
            raise ValueError(msg)
        if not 0.0 < smoothing_alpha <= 1.0:
            msg = "smoothing_alpha must be in (0.0, 1.0]"
            raise ValueError(msg)
        if max_center_distance_ratio < 0.0:
            msg = "max_center_distance_ratio must be >= 0.0"
            raise ValueError(msg)

        self.iou_threshold = iou_threshold
        self.max_missed_frames = max_missed_frames
        self.smoothing_alpha = smoothing_alpha
        self.max_center_distance_ratio = max_center_distance_ratio
        self._next_track_id = 1
        self._tracks: dict[int, TrackState] = {}
        self._velocities: dict[int, tuple[float, float]] = {}
        self._last_texts: dict[int, str] = {}

    def _smooth_bbox(self, prev: BoundingBox, current: BoundingBox) -> BoundingBox:
        a = self.smoothing_alpha
        b = 1.0 - a
        return BoundingBox(
            x_min=round(a * current.x_min + b * prev.x_min, 4),
            y_min=round(a * current.y_min + b * prev.y_min, 4),
            x_max=round(a * current.x_max + b * prev.x_max, 4),
            y_max=round(a * current.y_max + b * prev.y_max, 4),
        )

    def update(
        self,
        frame_index: int,
        predictions: Sequence[PlatePredictionResult],
    ) -> tuple[TrackedPlateDetection, ...]:
        candidate_pairs: list[tuple[float, int, int]] = []
        for track_id, track in self._tracks.items():
            steps = max(1, frame_index - track.last_frame_index)
            predicted_bbox = _predict_bbox(
                track.bbox,
                self._velocities.get(track_id, (0.0, 0.0)),
                steps,
            )
            for det_idx, pred in enumerate(predictions):
                iou = max(
                    compute_iou(track.bbox, pred.bbox),
                    compute_iou(predicted_bbox, pred.bbox),
                )
                if iou >= self.iou_threshold:
                    candidate_pairs.append((1.0 + iou, track_id, det_idx))
                elif self.max_center_distance_ratio > 0.0:
                    dist_ratio, area_ratio = _center_distance_ratio(predicted_bbox, pred.bbox)
                    last_text = self._last_texts.get(track_id, "")
                    if (
                        pred.plate_text
                        and last_text
                        and pred.plate_text == last_text
                        and dist_ratio <= self.max_center_distance_ratio * 2.0
                    ):
                        candidate_pairs.append((0.95, track_id, det_idx))
                    elif dist_ratio <= self.max_center_distance_ratio and area_ratio <= 4.0:
                        score = max(
                            0.01,
                            1.0 - (dist_ratio / (self.max_center_distance_ratio + 1.0)),
                        )
                        candidate_pairs.append((score, track_id, det_idx))

        candidate_pairs.sort(key=lambda item: (-item[0], item[1], item[2]))
        matched_tracks: set[int] = set()
        matched_dets: dict[int, int] = {}

        for _, track_id, det_idx in candidate_pairs:
            if track_id in matched_tracks or det_idx in matched_dets:
                continue
            matched_tracks.add(track_id)
            matched_dets[det_idx] = track_id

        updated_tracks: dict[int, TrackState] = {}
        for track_id, prev_track in self._tracks.items():
            if track_id not in matched_tracks:
                missed = prev_track.missed_frames + 1
                if missed <= self.max_missed_frames:
                    updated_tracks[track_id] = TrackState(
                        track_id=track_id,
                        bbox=prev_track.bbox,
                        hits=prev_track.hits,
                        age=prev_track.age + 1,
                        missed_frames=missed,
                        last_frame_index=prev_track.last_frame_index,
                    )
                else:
                    self._velocities.pop(track_id, None)
                    self._last_texts.pop(track_id, None)

        outputs: list[TrackedPlateDetection] = []
        for det_idx, pred in enumerate(predictions):
            if det_idx in matched_dets:
                tid = matched_dets[det_idx]
                prev = self._tracks[tid]
                dt_frames = max(1, frame_index - prev.last_frame_index)
                prev_cx = (prev.bbox.x_min + prev.bbox.x_max) * 0.5
                prev_cy = (prev.bbox.y_min + prev.bbox.y_max) * 0.5
                pred_cx = (pred.bbox.x_min + pred.bbox.x_max) * 0.5
                pred_cy = (pred.bbox.y_min + pred.bbox.y_max) * 0.5
                new_vx = (pred_cx - prev_cx) / float(dt_frames)
                new_vy = (pred_cy - prev_cy) / float(dt_frames)
                if tid in self._velocities:
                    old_vx, old_vy = self._velocities[tid]
                    self._velocities[tid] = (
                        0.6 * new_vx + 0.4 * old_vx,
                        0.6 * new_vy + 0.4 * old_vy,
                    )
                else:
                    self._velocities[tid] = (new_vx, new_vy)
                self._last_texts[tid] = pred.plate_text
                smoothed = self._smooth_bbox(prev.bbox, pred.bbox)
                new_state = TrackState(
                    track_id=tid,
                    bbox=smoothed,
                    hits=prev.hits + 1,
                    age=prev.age + 1,
                    missed_frames=0,
                    last_frame_index=frame_index,
                )
            else:
                tid = self._next_track_id
                self._next_track_id += 1
                self._velocities[tid] = (0.0, 0.0)
                self._last_texts[tid] = pred.plate_text
                new_state = TrackState(
                    track_id=tid,
                    bbox=pred.bbox,
                    hits=1,
                    age=1,
                    missed_frames=0,
                    last_frame_index=frame_index,
                )
            updated_tracks[tid] = new_state
            outputs.append(
                TrackedPlateDetection(
                    track_id=tid,
                    frame_index=frame_index,
                    prediction=pred,
                    track_hits=new_state.hits,
                )
            )

        self._tracks = updated_tracks
        return tuple(outputs)

    def active_tracks(self) -> tuple[TrackState, ...]:
        return tuple(self._tracks[k] for k in sorted(self._tracks.keys()))


__all__ = [
    "MultiObjectTrackerProtocol",
    "PlateTracker",
    "TrackState",
    "TrackedPlateDetection",
]
