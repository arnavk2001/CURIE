"""Phase 6 tests: containerization and deployment artifacts validation."""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def _read(rel_path: str) -> str:
    return (ROOT / rel_path).read_text(encoding="utf-8")


def test_dockerfile_exists_and_installs_requirements():
    dockerfile = _read("Dockerfile")

    assert "FROM python:3.11-slim" in dockerfile
    assert "COPY requirements.txt ./" in dockerfile
    assert "pip install --no-cache-dir -r requirements.txt" in dockerfile
    assert "CMD [\"python\", \"-m\", \"cloud_service.app\"]" in dockerfile


def test_compose_defines_core_services():
    compose = _read("docker-compose.yml")

    assert "cloud-service:" in compose
    assert "robot-service:" in compose
    assert "command: [\"python\", \"-m\", \"cloud_service.app\"]" in compose
    assert "command: [\"python\", \"-m\", \"robot.robot_service\"]" in compose
    assert "CLOUD_HOST: cloud-service" in compose
    assert "depends_on:" in compose


def test_compose_exposes_phase4_mesh_ports_and_healthcheck():
    compose = _read("docker-compose.yml")

    assert "8000:8000" in compose
    assert "5555:5555" in compose
    assert "5655:5655" in compose
    assert "5755-5790:5755-5790" in compose
    assert "healthcheck:" in compose
    assert "http://127.0.0.1:8000/health" in compose


def test_phase6_demo_script_exists_with_compose_commands():
    script = _read("scripts/run_phase6_demo.sh")

    assert "docker compose up --build -d cloud-service robot-service" in script
    assert "docker compose --profile demo up --build --abort-on-container-exit user-cli user-ws" in script
    assert "docker compose down" in script
