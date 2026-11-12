"""Tests for catalog loading and validation."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import pytest

from lottery_intelligence.domain import registry
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.exceptions import ConfigurationError, UnknownLotteryError

EXPECTED_SLUGS = {
    "mega-sena",
    "lotofacil",
    "quina",
    "lotomania",
    "dupla-sena",
    "timemania",
    "dia-de-sorte",
    "super-sete",
}

MINIMAL_SPEC = """
slug: {slug}
name: {name}
provider_slug: test
numbers:
  minimum: 1
  maximum: 10
  draw_size: 5
  pick_size: 5
draws_per_contest: 1
prize_tiers: [5]
"""


def write_spec(directory: Path, filename: str, content: str) -> Path:
    path = directory / filename
    path.write_text(content, encoding="utf-8")
    return path


def test_catalog_contains_every_supported_modality(catalog: Mapping[str, LotterySpec]) -> None:
    assert set(catalog) == EXPECTED_SLUGS


def test_every_spec_is_usable(catalog: Mapping[str, LotterySpec]) -> None:
    for slug, spec in catalog.items():
        assert spec.slug == slug
        assert spec.outcome_space > 0
        assert spec.prize_tiers, f"{slug} must declare prize tiers"
        assert spec.draw_size <= spec.universe_size
        assert spec.pick_size <= spec.universe_size
        assert spec.official_url is not None and spec.official_url.startswith("https://")


def test_provider_slug_is_unique(catalog: Mapping[str, LotterySpec]) -> None:
    provider_slugs = [spec.provider_slug for spec in catalog.values()]
    assert len(provider_slugs) == len(set(provider_slugs))


def test_get_spec_returns_same_instance(catalog: Mapping[str, LotterySpec]) -> None:
    assert registry.get_spec("mega-sena") is catalog["mega-sena"]


def test_catalog_is_cached() -> None:
    assert registry.load_catalog() is registry.load_catalog()


def test_clear_cache_forces_reload() -> None:
    first = registry.load_catalog()
    registry.clear_cache()
    second = registry.load_catalog()
    assert first is not second
    assert first == second


def test_unknown_slug_raises_with_known_options() -> None:
    with pytest.raises(UnknownLotteryError) as excinfo:
        registry.get_spec("loteria-inexistente")
    assert "loteria-inexistente" in str(excinfo.value)
    assert "mega-sena" in str(excinfo.value)


def test_list_specs_is_sorted(catalog: Mapping[str, LotterySpec]) -> None:
    slugs = [spec.slug for spec in registry.list_specs()]
    assert slugs == sorted(slugs)
    assert len(slugs) == len(catalog)


def test_missing_directory_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="not found"):
        registry.load_catalog(tmp_path / "missing")


def test_empty_directory_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="no lottery YAML"):
        registry.load_catalog(tmp_path)


def test_invalid_yaml_raises(tmp_path: Path) -> None:
    write_spec(tmp_path, "broken.yaml", "slug: [unclosed")
    with pytest.raises(ConfigurationError, match="invalid YAML"):
        registry.load_catalog(tmp_path)


def test_non_mapping_document_raises(tmp_path: Path) -> None:
    write_spec(tmp_path, "list.yaml", "- a\n- b\n")
    with pytest.raises(ConfigurationError, match="mapping"):
        registry.load_catalog(tmp_path)


def test_invalid_spec_reports_file_and_details(tmp_path: Path) -> None:
    write_spec(
        tmp_path,
        "bad.yaml",
        MINIMAL_SPEC.format(slug="bad", name="Bad").replace("maximum: 10", "maximum: 1"),
    )
    with pytest.raises(ConfigurationError, match="invalid lottery specification"):
        registry.load_catalog(tmp_path)


def test_slug_must_match_filename(tmp_path: Path) -> None:
    write_spec(tmp_path, "wrong-name.yaml", MINIMAL_SPEC.format(slug="other", name="Other"))
    with pytest.raises(ConfigurationError, match="must match the file name"):
        registry.load_catalog(tmp_path)


def test_custom_catalog_directory_is_used(tmp_path: Path) -> None:
    write_spec(tmp_path, "custom.yaml", MINIMAL_SPEC.format(slug="custom", name="Custom"))
    catalog = registry.load_catalog(tmp_path)
    assert set(catalog) == {"custom"}
    assert catalog["custom"].name == "Custom"


def test_project_root_points_to_repository() -> None:
    root = registry.project_root()
    assert (root / "pyproject.toml").is_file()
    assert (root / "config" / "lotteries").is_dir()
