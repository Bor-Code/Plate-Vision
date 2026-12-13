from plate_vision.serving.routers.domain import build_domain_router
from plate_vision.serving.routers.inference import build_inference_router
from plate_vision.serving.routers.operations import build_operations_router

__all__ = [
    "build_domain_router",
    "build_inference_router",
    "build_operations_router",
]
