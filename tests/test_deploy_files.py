"""Contratos de Dockerfile, compose y CI (FR-023, FR-024)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_dockerfile_contract():
    text = _read("Dockerfile")
    assert '"--workers", "2"' in text
    assert "HEALTHCHECK" in text and "/salud/" in text
    assert "USER app" in text and "--no-dev" in text


def test_compose_contract():
    text = _read("deploy/compose.yml")
    assert "mem_limit: 512m" in text and "env_file:" in text


def test_ci_contract():
    text = _read(".github/workflows/ci.yml")
    for needle in ("push:", "pull_request:", "mysql:8.4", "uv sync --frozen",
                   "ruff format --check", "ruff check", "pytest"):  # fmt: skip
        assert needle in text


def test_ci_db_user_can_create_test_database():
    assert "DB_USER: root" in _read(".github/workflows/ci.yml")
