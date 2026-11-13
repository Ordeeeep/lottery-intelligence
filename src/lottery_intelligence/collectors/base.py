"""Collector contract shared by every data source.

A collector knows *how to talk to one provider* and returns validated draws.
It never writes to the database: persistence is the job of the sink passed to
:class:`~lottery_intelligence.collectors.service.CollectionService`.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

from ..domain.draw import Draw
from ..domain.spec import LotterySpec
from ..exceptions import ConfigurationError, ParseError
from .http import HttpClient
from .raw_store import RawStore


def utcnow() -> datetime:
    """Timezone-aware current time, used as ``collected_at``."""
    return datetime.now(tz=UTC)


@runtime_checkable
class Collector(Protocol):
    """Interface that every data source adapter implements."""

    provider: str
    spec: LotterySpec

    def fetch_latest(self) -> list[Draw]:
        """Fetch the most recent published contest."""
        ...

    def fetch_contest(self, contest: int, *, force: bool = False) -> list[Draw]:
        """Fetch one contest, reusing the raw archive unless ``force`` is set."""
        ...


def decode_json(content: bytes, *, source: str) -> Mapping[str, Any]:
    """Decode a JSON payload trying UTF-8 first, then Latin-1.

    Raises:
        ParseError: when the body is not JSON or not a JSON object.
    """
    text: str | None = None
    for encoding in ("utf-8", "latin-1"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:  # pragma: no cover - latin-1 decodes any byte sequence
        raise ParseError(f"cannot decode payload from {source}", context={"source": source})
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        raise ParseError(
            f"invalid JSON from {source}", context={"source": source, "error": str(error)}
        ) from error
    if not isinstance(payload, Mapping):
        raise ParseError(f"expected a JSON object from {source}", context={"source": source})
    return payload


def build_collector(
    spec: LotterySpec,
    *,
    client: HttpClient,
    raw_store: RawStore | None = None,
) -> Collector:
    """Instantiate the collector configured for a lottery.

    The provider is declared in the catalog (``provider:``), which is what makes
    source precedence configurable per modality (ADR 0003).
    """
    # Imported lazily so the concrete adapters can import this module freely.
    from .caixa import CaixaCollector
    from .mirror import MirrorCollector

    if spec.provider == "caixa":
        return CaixaCollector(spec, client=client, raw_store=raw_store)
    if spec.provider == "loteriascaixa-api":
        return MirrorCollector(spec, client=client, raw_store=raw_store)
    raise ConfigurationError(
        f"{spec.slug}: unknown provider {spec.provider!r}",
        context={
            "lottery": spec.slug,
            "provider": spec.provider,
            "known": "caixa, loteriascaixa-api",
        },
    )


__all__ = ["Collector", "build_collector", "decode_json", "utcnow"]
