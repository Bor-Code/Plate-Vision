from plate_vision.serving.routers.auth import build_auth_router
from plate_vision.serving.routers.campus import build_campus_router
from plate_vision.serving.routers.commerce import build_commerce_router
from plate_vision.serving.routers.domain import build_domain_router
from plate_vision.serving.routers.facility import build_facility_router
from plate_vision.serving.routers.inference import build_inference_router
from plate_vision.serving.routers.operations import build_operations_router

__all__ = [
    "build_auth_router",
    "build_campus_router",
    "build_commerce_router",
    "build_domain_router",
    "build_facility_router",
    "build_inference_router",
    "build_operations_router",
]
