# Container Deployment and Smoke Verification

Plate-Vision provides a production-hardened multi-stage `docker/Dockerfile` and `docker/docker-compose.yml`.

## Container Architecture

- **Builder Stage (`python:3.11-slim`)**: Installs dependencies reproducibly from `uv.lock` (`uv sync --frozen --no-dev --no-editable`) into `/build/.venv`.
- **Runtime Stage (`python:3.11-slim`)**: Copies only `/app/.venv` and `/app/configs`, runs as unprivileged user `appuser` (`UID 10001`, `GID 10001`), exposes port `8000`, and configures a native container `HEALTHCHECK` against `http://127.0.0.1:8000/healthz`.

## Building and Running

```bash
docker build -f docker/Dockerfile -t plate-vision:latest .
docker compose -f docker/docker-compose.yml up -d
```

## Cloud PaaS Deployment (Render, Railway, Fly.io)

Plate-Vision binds dynamically to `${PORT:-8000}` and trusts `X-Forwarded-Proto` / `X-Forwarded-For` headers automatically when `PLATE_VISION_TRUST_PROXY_HEADERS=true`.

- **Render (`render.yaml`)**: Deploy via Blueprint (`https://render.com/deploy?repo=https://github.com/Bor-Code/Plate-Vision`) with auto-generated `PLATE_VISION_ADMIN_PASSWORD` / `PLATE_VISION_OPERATOR_PASSWORD` and automatic HTTPS (`*.onrender.com`).
- **Railway (`railway.toml`)**: Create a new project from the GitHub repository; Railway builds `docker/Dockerfile` and exposes `/healthz` over HTTPS (`*.up.railway.app`).
- **Fly.io (`fly.toml`)**: Launch with `fly launch --copy-config --no-deploy`, set `fly secrets set PLATE_VISION_ADMIN_PASSWORD=... PLATE_VISION_OPERATOR_PASSWORD=...`, and run `fly deploy` (`*.fly.dev`).
- **Resource & Database Notes**: Enabling live ONNX ALPR (`INSTALL_ALPR=true`) requires >= 1 GB RAM; set `PLATE_VISION_DATABASE_URL` (`postgresql://...`) for managed PostgreSQL (e.g., Neon or Supabase) to persist users, sessions, audit logs, sites, and background jobs across restarts.
- **Keep-Alive on Free Tier**: Configure `HEAD /healthz` or `GET /ping` in UptimeRobot, or set the GitHub repository variable `RENDER_HEALTHCHECK_URL=https://<your-app>.onrender.com/ping` to enable `.github/workflows/keepalive.yml`.
- **Low-RAM Cloud Plate Scanning (`cloud_api`)**: On 512 MB tiers where `INSTALL_ALPR=true` exceeds RAM limits, set `PLATE_VISION_INFERENCE_BACKEND=cloud_api`, `PLATE_VISION_CLOUD_OCR_PROVIDER=plate_recognizer` (or `ocr_space` / `generic`), and `PLATE_VISION_CLOUD_OCR_API_KEY=<token>`.

## CI Smoke Verification

The GitHub Actions workflow (`.github/workflows/ci.yml`) runs an automated container and service smoke check verifying:
1. Multi-stage `Dockerfile` and `docker-compose.yml` structure and non-root execution directives.
2. Live ONNX export and end-to-end FastAPI smoke requests (`/healthz`, `/readyz`, `/v1/predict`, `/metrics`).
