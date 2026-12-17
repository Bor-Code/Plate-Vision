FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

ARG INSTALL_ALPR=false
ARG INSTALL_POSTGRES=false

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.5.14 /uv /uvx /bin/
COPY pyproject.toml uv.lock .python-version LICENSE README.md ./
COPY src/ ./src/

RUN if [ "$INSTALL_ALPR" = "true" ]; then uv sync --frozen --no-dev --no-editable --extra alpr; else uv sync --frozen --no-dev --no-editable; fi && \
    if [ "$INSTALL_POSTGRES" = "true" ]; then uv pip install --python /app/.venv/bin/python "psycopg[binary]>=3.2.0,<4.0.0"; fi


FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    PORT="8000" \
    PLATE_VISION_ENVIRONMENT="production" \
    PLATE_VISION_SERVING__HOST="0.0.0.0" \
    PLATE_VISION_SERVING__PORT="8000"

RUN groupadd --gid 10001 appgroup && \
    useradd --uid 10001 --gid appgroup --shell /usr/sbin/nologin --create-home appuser

WORKDIR /app

COPY --from=builder --chown=appuser:appgroup /app/.venv /app/.venv
COPY --chown=appuser:appgroup configs/ /app/configs/
RUN mkdir -p /app/data /home/appuser/.cache && \
    chown -R appuser:appgroup /app/data /home/appuser/.cache

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD ["/app/.venv/bin/python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/healthz', timeout=3)"]

CMD ["sh", "-c", "exec /app/.venv/bin/python -m uvicorn plate_vision.serving.app:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]
