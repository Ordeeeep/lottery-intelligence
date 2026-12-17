"""Running schema migrations from Python (CLI and deployment scripts).

``alembic upgrade head`` and ``lottery-intel db init`` must do exactly the same
thing, otherwise a database bootstrapped by the CLI would have no
``alembic_version`` stamp and a later migration would fail. Both paths therefore
go through this module.
"""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Inspector, inspect

from ..exceptions import ConfigurationError
from ..logging import get_logger
from .engine import create_engine_for_url

_LOG = get_logger(__name__)


def alembic_config(database_url: str) -> Config:
    """Build an Alembic config pointing at this checkout's migrations."""
    from ..domain.registry import project_root

    root = project_root()
    if not (root / "alembic.ini").is_file():
        root = Path.cwd()
    ini = root / "alembic.ini"
    if not ini.is_file():
        raise ConfigurationError(
            f"alembic.ini not found at {ini}",
            context={"hint": "run migrations from a repository checkout or Docker image"},
        )
    config = Config(str(ini))
    config.set_main_option("script_location", str(root / "migrations"))
    # Passed explicitly so the CLI honours LI_DATABASE_URL/.env instead of the
    # placeholder URL in alembic.ini.
    config.attributes["database_url"] = database_url
    return config


def upgrade_database(database_url: str) -> None:
    """Apply every pending migration (idempotent)."""
    config = alembic_config(database_url)
    _LOG.info("applying migrations", extra={"context": {"url": _redact(database_url)}})
    command.upgrade(config, "head")


def schema_exists(inspector: Inspector) -> bool:
    """Whether the analytical tables are present."""
    return inspector.has_table("draws") and inspector.has_table("draw_numbers")


def database_schema_ready(database_url: str) -> bool:
    """Open a short-lived connection and check for the core tables."""
    engine = create_engine_for_url(database_url, pool_size=1)
    try:
        return schema_exists(inspect(engine))
    finally:
        engine.dispose()


def _redact(url: str) -> str:
    """Hide the password before logging a connection string."""
    if "@" not in url:
        return url
    scheme, _, rest = url.partition("://")
    credentials, _, host = rest.rpartition("@")
    if ":" in credentials:
        user, _, _password = credentials.partition(":")
        return f"{scheme}://{user}:***@{host}"
    return url


__all__ = [
    "alembic_config",
    "database_schema_ready",
    "schema_exists",
    "upgrade_database",
]
