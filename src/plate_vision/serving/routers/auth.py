from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from plate_vision.serving.auth import SessionManager, extract_session_token
from plate_vision.serving.schemas import (
    AuthLoginRequest,
    AuthLoginResponse,
    AuthLogoutResponse,
    AuthUserResponse,
    StructuredErrorResponse,
)
from plate_vision.serving.state import ServingState


def _resolve_session_manager(state: ServingState) -> SessionManager:
    if state.session_manager is not None:
        return state.session_manager
    return SessionManager(
        admin_username=state.config.admin_username,
        admin_password=state.config.admin_password,
        operator_username=state.config.operator_username,
        operator_password=state.config.operator_password,
        ttl_seconds=state.config.session_ttl_seconds,
    )


def build_auth_router(state: ServingState) -> APIRouter:
    router = APIRouter()

    @router.post("/v1/auth/login", response_model=AuthLoginResponse | StructuredErrorResponse)
    async def auth_login(payload: AuthLoginRequest) -> AuthLoginResponse | JSONResponse:
        manager = _resolve_session_manager(state)
        auth_result = manager.authenticate(payload.username, payload.password)
        if auth_result is None:
            state.metrics.record_error("UNAUTHORIZED")
            state.metrics.record_request("/v1/auth/login", 401, 0.1)
            err = StructuredErrorResponse(
                error_code="UNAUTHORIZED",
                message="Invalid username or password",
                details={},
            )
            return JSONResponse(status_code=401, content=err.model_dump())

        token, user = auth_result
        state.metrics.record_request("/v1/auth/login", 200, 0.1)
        return AuthLoginResponse(
            token=token,
            user=AuthUserResponse(
                username=user.username,
                role=user.role,
                display_name=user.display_name,
                permissions=user.permissions,
            ),
        )

    @router.get("/v1/auth/me", response_model=AuthUserResponse | StructuredErrorResponse)
    async def auth_me(request: Request) -> AuthUserResponse | JSONResponse:
        manager = _resolve_session_manager(state)
        token = extract_session_token(request.headers)
        user = manager.get_session(token)
        if user is None:
            state.metrics.record_error("UNAUTHORIZED")
            state.metrics.record_request("/v1/auth/me", 401, 0.1)
            err = StructuredErrorResponse(
                error_code="UNAUTHORIZED",
                message="Missing or expired session",
                details={},
            )
            return JSONResponse(status_code=401, content=err.model_dump())

        state.metrics.record_request("/v1/auth/me", 200, 0.1)
        return AuthUserResponse(
            username=user.username,
            role=user.role,
            display_name=user.display_name,
            permissions=user.permissions,
        )

    @router.post("/v1/auth/logout", response_model=AuthLogoutResponse)
    async def auth_logout(request: Request) -> AuthLogoutResponse:
        manager = _resolve_session_manager(state)
        token = extract_session_token(request.headers)
        revoked = manager.revoke(token)
        state.metrics.record_request("/v1/auth/logout", 200, 0.1)
        return AuthLogoutResponse(logged_out=revoked)

    return router
