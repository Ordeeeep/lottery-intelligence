"""Repository-level guardrails: layout, imports and public documentation."""

from __future__ import annotations

import importlib
import tomllib
from pathlib import Path

import pytest

import lottery_intelligence
from lottery_intelligence.domain.registry import project_root

SUBPACKAGES = [
    "lottery_intelligence.analytics",
    "lottery_intelligence.collectors",
    "lottery_intelligence.database",
    "lottery_intelligence.domain",
    "lottery_intelligence.generators",
    "lottery_intelligence.models",
    "lottery_intelligence.statistics",
]


@pytest.mark.parametrize("module_name", SUBPACKAGES)
def test_subpackage_is_importable(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert module.__doc__, f"{module_name} must document its responsibility"


def test_version_matches_pyproject() -> None:
    pyproject = project_root() / "pyproject.toml"
    metadata = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    assert metadata["project"]["version"] == lottery_intelligence.__version__


def test_expected_top_level_files_exist() -> None:
    root = project_root()
    for relative in [
        "README.md",
        "LICENSE",
        "CHANGELOG.md",
        "SECURITY.md",
        "CODE_OF_CONDUCT.md",
        "pyproject.toml",
        "requirements.txt",
        "Dockerfile",
        "docker-compose.yml",
        ".env.example",
        ".gitignore",
        "alembic.ini",
        "docs/ARCHITECTURE.md",
        "docs/DATA_SOURCES.md",
        "docs/ROADMAP.md",
        "docs/DEPLOYMENT.md",
        "config/lotteries",
        "data/raw",
        "data/processed",
        "scripts",
        "tests",
    ]:
        assert (root / relative).exists(), f"missing {relative}"


def test_readme_states_the_randomness_disclaimer() -> None:
    readme = (project_root() / "README.md").read_text(encoding="utf-8").lower()
    assert "aleat" in readme, "README must state that draws are random events"
    assert "não preveem" in readme, "README must say frequencies do not predict"
    assert "aumenta a probabilidade" in readme, "README must deny any probability advantage"


def test_public_api_exports_are_importable() -> None:
    for name in lottery_intelligence.__all__:
        assert getattr(lottery_intelligence, name) is not None


def test_data_directories_are_gitignored() -> None:
    root: Path = project_root()
    ignored = (root / ".gitignore").read_text(encoding="utf-8")
    assert "data/raw/*" in ignored, "raw payloads must never be versioned"
    assert "data/processed/*" in ignored, "derived datasets must never be versioned"
    assert (root / "data" / "raw").is_dir()
    assert (root / "data" / "processed").is_dir()
