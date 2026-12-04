import builtins
import sys
from collections.abc import Mapping, Sequence
from types import SimpleNamespace

import pytest

from plate_vision.config.schema import ServingConfig
from plate_vision.pipeline import (
    DEFAULT_FAST_ALPR_DETECTOR_MODEL,
    DEFAULT_FAST_ALPR_OCR_MODEL,
    FastAlprConfig,
    FastAlprPipeline,
    PipelineInferenceResult,
    PlatePipelineProtocol,
    is_fast_alpr_available,
)
from plate_vision.serving.app import load_pipeline_from_config
from plate_vision.utils.exceptions import (
    CorruptedImageError,
    InferenceTimeoutError,
    InvalidInputError,
    ModelLoadError,
)
from plate_vision.utils.storage import InMemoryPredictionStore, PredictionCache


class _FakeBgrBuffer:
    def __init__(self, height: int, width: int) -> None:
        self.shape = (height, width, 3)


def _fake_decoder(raw: bytes) -> _FakeBgrBuffer:
    _ = raw
    return _FakeBgrBuffer(400, 600)


def test_fast_alpr_pipeline_prediction_cache_and_audit() -> None:
    calls = {"count": 0}

    class _FakeEngine:
        def predict(self, image: object) -> list[object]:
            _ = image
            calls["count"] += 1
            return [
                SimpleNamespace(
                    detection=SimpleNamespace(
                        confidence=0.92,
                        bounding_box=SimpleNamespace(x1=120.0, y1=180.0, x2=280.0, y2=220.0),
                    ),
                    ocr=SimpleNamespace(text="34SVS06", confidence=[0.9, 1.0]),
                ),
                SimpleNamespace(
                    detection=SimpleNamespace(
                        confidence=0.70,
                        bounding_box=SimpleNamespace(x1=10.0, y1=10.0, x2=50.0, y2=30.0),
                    ),
                    ocr=None,
                ),
            ]

    cache: PredictionCache[PipelineInferenceResult] = PredictionCache(max_entries=8)
    store = InMemoryPredictionStore()
    pipeline = FastAlprPipeline(
        config=FastAlprConfig(country_code="TR"),
        cache=cache,
        storage=store,
        alpr_engine=_FakeEngine(),
        image_decoder=_fake_decoder,
    )
    assert isinstance(pipeline, PlatePipelineProtocol)

    res1 = pipeline.predict_bytes(b"jpeg-bytes-1")
    assert len(res1.plates) == 1
    assert res1.plates[0].plate_text == "34SVS06"
    assert res1.plates[0].recognition_confidence == 0.95
    assert res1.plates[0].bbox.x_min == 120.0
    assert res1.plates[0].bbox.y_max == 220.0
    assert res1.image_width == 600
    assert res1.image_height == 400
    assert calls["count"] == 1

    res2 = pipeline.predict_bytes(b"jpeg-bytes-1")
    assert res2.plates[0].plate_text == "34SVS06"
    assert calls["count"] == 1

    records = store.list_records()
    assert len(records) == 2
    assert records[0].cached is False
    assert records[1].cached is True


def test_fast_alpr_pipeline_error_handling(monkeypatch: pytest.MonkeyPatch) -> None:
    class _EmptyEngine:
        def predict(self, image: object) -> list[object]:
            _ = image
            return [
                SimpleNamespace(
                    detection=SimpleNamespace(confidence=0.8, bounding_box=None),
                    ocr=SimpleNamespace(text="34ABC123", confidence=0.8),
                ),
                SimpleNamespace(
                    detection=SimpleNamespace(
                        confidence=0.8,
                        bounding_box=SimpleNamespace(x1=1, y1=1, x2=50, y2=20),
                    ),
                    ocr=SimpleNamespace(text="   ", confidence=0.8),
                ),
            ]

    pipeline = FastAlprPipeline(
        alpr_engine=_EmptyEngine(),
        image_decoder=_fake_decoder,
    )
    empty_res = pipeline.predict_bytes(b"bytes", country_code="DE")
    assert empty_res.plates == ()

    with pytest.raises(InvalidInputError):
        pipeline.predict_bytes(b"")

    small_pipe = FastAlprPipeline(
        max_payload_bytes=4,
        alpr_engine=_EmptyEngine(),
        image_decoder=_fake_decoder,
    )
    with pytest.raises(InvalidInputError):
        small_pipe.predict_bytes(b"12345")

    bad_decode_pipe = FastAlprPipeline(
        alpr_engine=_EmptyEngine(),
        image_decoder=lambda _raw: None,
    )
    with pytest.raises(CorruptedImageError):
        bad_decode_pipe.predict_bytes(b"corrupt")

    tick_values = iter([10.0, 20.0])
    timeout_pipe = FastAlprPipeline(
        timeout_seconds=1.0,
        alpr_engine=_EmptyEngine(),
        image_decoder=_fake_decoder,
        clock=lambda: next(tick_values),
    )
    with pytest.raises(InferenceTimeoutError):
        timeout_pipe.predict_bytes(b"slow")

    monkeypatch.setattr(sys, "modules", dict(sys.modules))
    real_import = builtins.__import__

    def _fail_import(
        name: str,
        globals_dict: Mapping[str, object] | None = None,
        locals_dict: Mapping[str, object] | None = None,
        fromlist: Sequence[str] = (),
        level: int = 0,
    ) -> object:
        if name == "fast_alpr":
            raise ImportError("missing fast_alpr")
        return real_import(name, globals_dict, locals_dict, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", _fail_import)
    no_engine_pipe = FastAlprPipeline(image_decoder=_fake_decoder)
    with pytest.raises(ModelLoadError):
        no_engine_pipe.predict_bytes(b"ok")


def test_load_pipeline_from_config_selects_fast_alpr() -> None:
    cfg = ServingConfig(inference_backend="fast_alpr")
    assert cfg.fast_alpr_detector_model == DEFAULT_FAST_ALPR_DETECTOR_MODEL
    assert cfg.fast_alpr_ocr_model == DEFAULT_FAST_ALPR_OCR_MODEL
    default_alpr_cfg = FastAlprConfig()
    assert default_alpr_cfg.detector_model == "yolo-v9-s-608-license-plate-end2end"
    assert default_alpr_cfg.ocr_model == "cct-s-v2-global-model"
    loaded = load_pipeline_from_config(cfg)
    assert isinstance(loaded, FastAlprPipeline)
    assert isinstance(is_fast_alpr_available(), bool)
