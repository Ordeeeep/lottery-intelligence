"""Loading of the lottery catalog from YAML files.

The catalog lives in ``config/lotteries/*.yaml``. Each file is validated with
Pydantic, so a malformed or contradictory rule set fails loudly at startup
instead of producing wrong statistics later.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType

import yaml
from pydantic import ValidationError

from ..exceptions import ConfigurationError, UnknownLotteryError
from .spec import LotterySpec

_PROJECT_ROOT = Path(__file__).resolve().parents[3]

#: Directory holding one YAML file per lottery, relative to the project root.
CATALOG_DIRNAME = Path("config") / "lotteries"


def project_root() -> Path:
    """Best-effort project root of the current deployment."""
    return _PROJECT_ROOT


def default_config_dir() -> Path:
    """Default location of the lottery catalog."""
    return Path(os.getenv("LI_CONFIG_DIR") or _PROJECT_ROOT / CATALOG_DIRNAME)


def load_catalog(config_dir: Path | str | None = None) -> Mapping[str, LotterySpec]:
    """Load and validate every lottery in the catalog.

    The returned mapping is read-only and cached per directory: parsing happens
    once per process, and callers cannot corrupt the catalog by accident.

    Args:
        config_dir: Directory with ``*.yaml`` files. Defaults to
            ``config/lotteries`` at the project root.

    Returns:
        Read-only mapping of slug to specification, in file order.

    Raises:
        ConfigurationError: if the directory is missing, empty or invalid.
    """
    directory = Path(config_dir) if config_dir is not None else default_config_dir()
    return _catalog(str(directory.resolve()))


@lru_cache(maxsize=8)
def _catalog(directory: str) -> Mapping[str, LotterySpec]:
    """Cached loader keyed by the absolute directory path."""
    path = Path(directory)
    if not path.is_dir():
        raise ConfigurationError(
            f"lottery catalog directory not found: {path}",
            context={"hint": "set LI_CONFIG_DIR or check the deployment layout"},
        )
    files = sorted(path.glob("*.yaml"))
    if not files:
        raise ConfigurationError(
            f"no lottery YAML files found in {path}",
            context={"hint": "expected one file per modality, e.g. mega-sena.yaml"},
        )

    loaded: dict[str, LotterySpec] = {}
    for file in files:
        spec = _load_spec_file(file)
        if file.stem != spec.slug:
            raise ConfigurationError(
                f"{file.name}: slug {spec.slug!r} must match the file name",
                context={"file": str(file)},
            )
        if spec.slug in loaded:
            raise ConfigurationError(
                f"duplicate lottery slug: {spec.slug!r}", context={"file": str(file)}
            )
        loaded[spec.slug] = spec
    return MappingProxyType(loaded)


def _load_spec_file(file: Path) -> LotterySpec:
    try:
        payload = yaml.safe_load(file.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ConfigurationError(
            f"{file.name}: invalid YAML", context={"file": str(file)}
        ) from error
    if not isinstance(payload, dict):
        raise ConfigurationError(
            f"{file.name}: expected a mapping at the top level", context={"file": str(file)}
        )
    try:
        return LotterySpec.model_validate(payload)
    except ValidationError as error:
        raise ConfigurationError(
            f"{file.name}: invalid lottery specification",
            context={"file": str(file), "details": error.errors(include_url=False)},
        ) from error


def get_spec(slug: str, *, config_dir: Path | str | None = None) -> LotterySpec:
    """Return the specification of one lottery.

    Raises:
        UnknownLotteryError: if ``slug`` is not in the catalog.
    """
    catalog = load_catalog(config_dir)
    try:
        return catalog[slug]
    except KeyError:
        raise UnknownLotteryError(slug, tuple(catalog)) from None


def list_specs(*, config_dir: Path | str | None = None) -> list[LotterySpec]:
    """Return every specification, ordered by slug."""
    catalog = load_catalog(config_dir)
    return [catalog[slug] for slug in sorted(catalog)]


def clear_cache() -> None:
    """Drop the in-memory catalog cache (used by tests and long-running apps)."""
    _catalog.cache_clear()


__all__ = [
    "CATALOG_DIRNAME",
    "clear_cache",
    "default_config_dir",
    "get_spec",
    "list_specs",
    "load_catalog",
    "project_root",
]
