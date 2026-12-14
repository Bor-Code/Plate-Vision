from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]


def test_production_readiness_docker_env_and_gitattributes() -> None:
    gitattributes = (ROOT_DIR / ".gitattributes").read_text(encoding="utf-8")
    assert "*.py text eol=lf" in gitattributes
    assert "*.bat text eol=crlf" in gitattributes

    env_example = (ROOT_DIR / ".env.example").read_text(encoding="utf-8")
    for required_key in (
        "PLATE_VISION_INFERENCE_BACKEND",
        "PLATE_VISION_ADMIN_USERNAME",
        "PLATE_VISION_ADMIN_PASSWORD",
        "PLATE_VISION_OPERATOR_USERNAME",
        "PLATE_VISION_OPERATOR_PASSWORD",
        "PLATE_VISION_AUDIT_SQLITE_PATH",
        "PLATE_VISION_AUTH_SQLITE_PATH",
        "PLATE_VISION_DOMAIN_SQLITE_PATH",
        "PLATE_VISION_WATCHLIST_PATH",
        "PLATE_VISION_RATE_LIMIT_RPM",
    ):
        assert required_key in env_example

    dockerfile = (ROOT_DIR / "docker" / "Dockerfile").read_text(encoding="utf-8")
    assert "USER appuser" in dockerfile
    assert "/app/data" in dockerfile
    assert "/home/appuser/.cache" in dockerfile
    assert "HEALTHCHECK" in dockerfile

    compose = (ROOT_DIR / "docker" / "docker-compose.yml").read_text(encoding="utf-8")
    assert "INSTALL_ALPR" in compose
    assert "plate_vision_data:/app/data" in compose
    assert "plate_vision_model_cache:/home/appuser/.cache" in compose
    assert "/app/data/auth.db" in compose
    assert "/app/data/domain.db" in compose
    assert "/app/data/audit.db" in compose
