import tomllib
from pathlib import Path

import yaml

ROOT_DIR = Path(__file__).resolve().parents[2]


def test_cloud_deploy_manifests_and_dynamic_port_dockerfile() -> None:
    dockerfile_text = (ROOT_DIR / "docker" / "Dockerfile").read_text(encoding="utf-8")
    assert "${PORT:-8000}" in dockerfile_text
    assert "os.environ.get('PORT', '8000')" in dockerfile_text
    assert "/app/.venv/bin/python -m uvicorn" in dockerfile_text
    assert "/build/.venv" not in dockerfile_text
    assert "README.md" in dockerfile_text
    assert "LICENSE" in dockerfile_text

    render_cfg = yaml.safe_load((ROOT_DIR / "render.yaml").read_text(encoding="utf-8"))
    services = render_cfg["services"]
    assert len(services) == 1
    svc = services[0]
    assert svc["runtime"] == "docker"
    assert svc["dockerfilePath"] == "./docker/Dockerfile"
    assert svc["healthCheckPath"] == "/healthz"
    env_keys = {item["key"] for item in svc["envVars"]}
    assert {
        "PLATE_VISION_TRUST_PROXY_HEADERS",
        "PLATE_VISION_WORKER_ENABLED",
        "PLATE_VISION_ADMIN_PASSWORD",
    } <= env_keys

    railway_cfg = tomllib.loads((ROOT_DIR / "railway.toml").read_text(encoding="utf-8"))
    assert railway_cfg["build"]["builder"] == "DOCKERFILE"
    assert railway_cfg["build"]["dockerfilePath"] == "docker/Dockerfile"
    assert railway_cfg["deploy"]["healthcheckPath"] == "/healthz"

    fly_cfg = tomllib.loads((ROOT_DIR / "fly.toml").read_text(encoding="utf-8"))
    assert fly_cfg["build"]["dockerfile"] == "docker/Dockerfile"
    assert fly_cfg["http_service"]["force_https"] is True
    assert fly_cfg["http_service"]["internal_port"] == 8000
    assert fly_cfg["mounts"][0]["destination"] == "/app/data"
