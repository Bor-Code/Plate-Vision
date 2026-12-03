import json
from pathlib import Path

from plate_vision.config.schema import RecognizerConfig
from plate_vision.data.synthetic import encode_grayscale_png
from plate_vision.detection.models import DetectorCheckpoint, DetectorMetrics
from plate_vision.detection.trainer import save_detector_checkpoint
from plate_vision.export.cli import run_export_cli
from plate_vision.recognition.charset import CharsetEncoder
from plate_vision.recognition.model import CRNNModel
from plate_vision.recognition.trainer import (
    RecognizerCheckpoint,
    RecognizerEpochMetrics,
    save_recognizer_checkpoint,
)
from plate_vision.video import VideoFrameInput, VideoFrameSampleConfig, VideoSourceMetadata
from plate_vision.video.cli import run_predict_video_cli


class _SampleVideoDecoder:
    def __init__(self, image_bytes: bytes) -> None:
        self._bytes = image_bytes

    def decode_frames(
        self,
        video_path: Path,
        config: VideoFrameSampleConfig,
    ) -> tuple[list[VideoFrameInput], VideoSourceMetadata]:
        raw_indices = [0, 1, 2, 3, 4]
        sampled = [idx for idx in raw_indices if idx % config.frame_stride == 0]
        if config.max_frames is not None:
            sampled = sampled[: config.max_frames]
        frames = [
            VideoFrameInput(
                frame_index=idx,
                timestamp_ms=round((idx * 1000.0) / 25.0, 4),
                image_bytes=self._bytes,
            )
            for idx in sampled
        ]
        meta = VideoSourceMetadata(
            source_path=str(video_path),
            is_video_file=True,
            fps=25.0,
            total_frames_read=len(raw_indices),
            sampled_frames=len(frames),
        )
        return frames, meta


def test_predict_video_cli_with_video_file_and_stride(tmp_path: Path) -> None:
    det_ckpt = tmp_path / "det.ckpt.json"
    save_detector_checkpoint(
        DetectorCheckpoint(
            epoch=2,
            best_fitness=0.92,
            metrics=DetectorMetrics(precision=0.93, recall=0.91, map50=0.94, map50_95=0.91),
            model_architecture="yolo11n.pt",
            input_size=640,
            state={"score_bias": 0.92},
        ),
        det_ckpt,
    )

    encoder = CharsetEncoder()
    model = CRNNModel(config=RecognizerConfig(), encoder=encoder, seed=42)
    sample_crop = [[120 for _ in range(128)] for _ in range(32)]
    model.compute_ctc_loss_and_update(
        sample_crop,
        encoder.encode("34ABC123"),
        learning_rate=0.01,
        grad_clip_norm=5.0,
    )
    rec_ckpt = tmp_path / "rec.ckpt.json"
    save_recognizer_checkpoint(
        RecognizerCheckpoint(
            epoch=2,
            best_exact_match=1.0,
            best_cer=0.0,
            metrics=RecognizerEpochMetrics(
                epoch=2,
                train_loss=0.1,
                val_loss=0.1,
                exact_match_accuracy=1.0,
                character_error_rate=0.0,
                positional_accuracy=1.0,
                learning_rate=0.001,
                amp_scale=1024.0,
            ),
            amp_scale=1024.0,
            charset="".join(encoder.characters),
            model_state=model.state_dict(),
        ),
        rec_ckpt,
    )

    onnx_dir = tmp_path / "onnx_out"
    run_export_cli(
        [
            "--detector-checkpoint",
            str(det_ckpt),
            "--recognizer-checkpoint",
            str(rec_ckpt),
            "--output-dir",
            str(onnx_dir),
        ]
    )

    video_path = tmp_path / "traffic_clip.mp4"
    video_path.write_bytes(b"mp4")
    textured = [[35 if (x + y) % 2 == 0 else 185 for x in range(160)] for y in range(80)]
    png_bytes = encode_grayscale_png(textured)

    out_json = tmp_path / "video_out" / "video_file_report.json"
    result = run_predict_video_cli(
        [
            "--detector-onnx",
            str(onnx_dir / "detector.onnx"),
            "--recognizer-onnx",
            str(onnx_dir / "recognizer.onnx"),
            "--video-file",
            str(video_path),
            "--frame-stride",
            "2",
            "--max-frames",
            "2",
            "--camera-id",
            "TOLL_CAM_02",
            "--output-json",
            str(out_json),
        ],
        video_decoder=_SampleVideoDecoder(png_bytes),
    )

    assert out_json.is_file()
    written = json.loads(out_json.read_text(encoding="utf-8"))
    assert written == result
    assert result["camera_id"] == "TOLL_CAM_02"
    assert result["frame_stride"] == 2
    assert result["frames_processed"] == 2
    assert result["unique_tracks"] >= 1
