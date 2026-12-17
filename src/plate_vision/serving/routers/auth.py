from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from plate_vision.serving.auth import SessionManager, extract_session_token
from plate_vision.serving.schemas import (
    AuthAuditLogItem,
    AuthAuditLogsResponse,
    AuthLoginRequest,
    AuthLoginResponse,
    AuthLogoutResponse,
    AuthPasswordChangeRequest,
    AuthSelfPasswordChangeRequest,
    AuthUserCreateRequest,
    AuthUserDeleteResponse,
    AuthUserResponse,
    AuthUsersListResponse,
    AuthUserStatusRequest,
    AuthUserSummary,
    AuthUserUnlockResponse,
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
        db_path=state.config.auth_sqlite_path,
    )


def build_auth_router(state: ServingState) -> APIRouter:
    router = APIRouter()

    @router.post("/v1/auth/login", response_model=AuthLoginResponse | StructuredErrorResponse)
    async def auth_login(payload: AuthLoginRequest) -> AuthLoginResponse | JSONResponse:
        manager = _resolve_session_manager(state)
        auth_result = manager.authenticate(payload.username, payload.password)
        if auth_result is None:
            locked, retry_after = manager.is_locked_out(payload.username)
            if locked:
                retry_sec = max(1, int(retry_after))
                state.metrics.record_error("RATE_LIMITED")
                state.metrics.record_request("/v1/auth/login", 429, 0.1)
                err = StructuredErrorResponse(
                    error_code="RATE_LIMITED",
                    message="Too many failed login attempts. Account temporarily locked.",
                    details={"retry_after_seconds": retry_sec},
                )
                return JSONResponse(
                    status_code=429,
                    content=err.model_dump(),
                    headers={"Retry-After": str(retry_sec)},
                )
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

    @router.post(
        "/v1/auth/me/password",
        response_model=AuthUserSummary | StructuredErrorResponse,
    )
    async def auth_change_own_password(
        request: Request,
        payload: AuthSelfPasswordChangeRequest,
    ) -> AuthUserSummary | JSONResponse:
        manager = _resolve_session_manager(state)
        token = extract_session_token(request.headers)
        user = manager.get_session(token)
        if user is None:
            state.metrics.record_error("UNAUTHORIZED")
            state.metrics.record_request("/v1/auth/me/password", 401, 0.1)
            err = StructuredErrorResponse(
                error_code="UNAUTHORIZED",
                message="Missing or expired session",
                details={},
            )
            return JSONResponse(status_code=401, content=err.model_dump())
        rec = manager.verify_and_change_password(
            user.username,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
        state.metrics.record_request("/v1/auth/me/password", 200, 0.1)
        return AuthUserSummary(
            username=rec.username,
            role=rec.role,
            display_name=rec.display_name,
            is_active=rec.is_active,
            created_at_ms=rec.created_at_ms,
        )

    @router.get("/v1/auth/users", response_model=AuthUsersListResponse)
    async def auth_list_users() -> AuthUsersListResponse:
        manager = _resolve_session_manager(state)
        records = manager.list_users()
        summaries = tuple(
            AuthUserSummary(
                username=item.username,
                role=item.role,
                display_name=item.display_name,
                is_active=item.is_active,
                created_at_ms=item.created_at_ms,
            )
            for item in records
        )
        state.metrics.record_request("/v1/auth/users", 200, 0.1)
        return AuthUsersListResponse(users=summaries, count=len(summaries))

    @router.post("/v1/auth/users", response_model=AuthUserSummary)
    async def auth_create_user(payload: AuthUserCreateRequest) -> AuthUserSummary:
        manager = _resolve_session_manager(state)
        rec = manager.create_user(
            username=payload.username,
            password=payload.password,
            role=payload.role,
            display_name=payload.display_name,
        )
        state.metrics.record_request("/v1/auth/users", 200, 0.1)
        return AuthUserSummary(
            username=rec.username,
            role=rec.role,
            display_name=rec.display_name,
            is_active=rec.is_active,
            created_at_ms=rec.created_at_ms,
        )

    @router.post("/v1/auth/users/{username}/status", response_model=AuthUserSummary)
    async def auth_set_user_status(
        username: str,
        payload: AuthUserStatusRequest,
    ) -> AuthUserSummary:
        manager = _resolve_session_manager(state)
        rec = manager.set_user_active(username, is_active=payload.is_active)
        state.metrics.record_request("/v1/auth/users/{username}/status", 200, 0.1)
        return AuthUserSummary(
            username=rec.username,
            role=rec.role,
            display_name=rec.display_name,
            is_active=rec.is_active,
            created_at_ms=rec.created_at_ms,
        )

    @router.post("/v1/auth/users/{username}/password", response_model=AuthUserSummary)
    async def auth_change_password(
        username: str,
        payload: AuthPasswordChangeRequest,
    ) -> AuthUserSummary:
        manager = _resolve_session_manager(state)
        rec = manager.change_password(username, new_password=payload.new_password)
        state.metrics.record_request("/v1/auth/users/{username}/password", 200, 0.1)
        return AuthUserSummary(
            username=rec.username,
            role=rec.role,
            display_name=rec.display_name,
            is_active=rec.is_active,
            created_at_ms=rec.created_at_ms,
        )

    @router.post("/v1/auth/users/{username}/unlock", response_model=AuthUserUnlockResponse)
    async def auth_unlock_user(username: str) -> AuthUserUnlockResponse:
        manager = _resolve_session_manager(state)
        unlocked = manager.unlock_user(username)
        state.metrics.record_request("/v1/auth/users/{username}/unlock", 200, 0.1)
        return AuthUserUnlockResponse(username=username, unlocked=unlocked)

    @router.get("/v1/auth/audit", response_model=AuthAuditLogsResponse)
    async def auth_audit_logs(
        limit: int = 50,
        username: str | None = None,
    ) -> AuthAuditLogsResponse:
        manager = _resolve_session_manager(state)
        items = manager.list_auth_audit(limit=limit, username=username)
        events = tuple(
            AuthAuditLogItem(
                timestamp_epoch_ms=ev.timestamp_epoch_ms,
                username=ev.username,
                event_type=ev.event_type,
                success=ev.success,
                detail=ev.detail,
            )
            for ev in items
        )
        state.metrics.record_request("/v1/auth/audit", 200, 0.1)
        return AuthAuditLogsResponse(events=events, count=len(events))

    @router.delete("/v1/auth/users/{username}", response_model=AuthUserDeleteResponse)
    async def auth_delete_user(username: str) -> AuthUserDeleteResponse:
        manager = _resolve_session_manager(state)
        deleted = manager.delete_user(username)
        state.metrics.record_request("/v1/auth/users/{username}", 200, 0.1)
        return AuthUserDeleteResponse(username=username, deleted=deleted)

    return router
