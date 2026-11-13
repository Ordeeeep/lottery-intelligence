"""Official Caixa collector (``servicebus2.caixa.gov.br``).

Covers seven of the eight modalities; Super Sete is served by the mirror adapted
in :mod:`lottery_intelligence.collectors.mirror`.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..domain.draw import Draw
from ..domain.spec import LotterySpec
from ..exceptions import ParseError
from ..logging import get_logger
from .base import decode_json, utcnow
from .http import HttpClient
from .normalizer import normalize_caixa
from .raw_store import RawStore

_LOG = get_logger(__name__)

#: Base URL of the official results API.
CAIXA_BASE_URL = "https://servicebus2.caixa.gov.br/portaldeloterias/api"

PROVIDER = "caixa"


class CaixaCollector:
    """Collector for the official Caixa JSON API."""

    provider = PROVIDER

    def __init__(
        self,
        spec: LotterySpec,
        *,
        client: HttpClient,
        raw_store: RawStore | None = None,
    ) -> None:
        self.spec = spec
        self._client = client
        self._raw_store = raw_store

    def url_for(self, contest: int | None = None) -> str:
        """Endpoint for the latest result or for a specific contest."""
        base = f"{CAIXA_BASE_URL}/{self.spec.provider_slug}"
        return base if contest is None else f"{base}/{contest}"

    def fetch_latest(self) -> list[Draw]:
        """Fetch the most recent published contest."""
        payload, url = self._payload(None)
        return self._normalize(payload, url)

    def fetch_contest(self, contest: int, *, force: bool = False) -> list[Draw]:
        """Fetch one contest, preferring the archived payload unless ``force``."""
        payload, url = self._payload(contest, force=force)
        return self._normalize(payload, url)

    # --------------------------------------------------------------- internals

    def _payload(
        self, contest: int | None, *, force: bool = False
    ) -> tuple[Mapping[str, Any], str]:
        url = self.url_for(contest)
        if contest is not None and not force and self._raw_store is not None:
            cached = self._raw_store.load(PROVIDER, self.spec.slug, contest)
            if cached is not None:
                _LOG.debug(
                    "using archived payload",
                    extra={"context": {"lottery": self.spec.slug, "contest": contest}},
                )
                source = str(self._raw_store.path_for(PROVIDER, self.spec.slug, contest))
                return decode_json(cached, source=source), url

        response = self._client.get(url)
        payload = decode_json(response.content, source=url)
        returned = _contest_number(payload, spec=self.spec)
        if contest is not None and returned is not None and returned != contest:
            raise ParseError(
                f"{self.spec.slug}: source returned contest {returned} "
                f"when {contest} was requested",
                context={"lottery": self.spec.slug, "requested": contest, "returned": returned},
            )
        if self._raw_store is not None and returned is not None:
            self._raw_store.save(PROVIDER, self.spec.slug, returned, response.content)
        return payload, url

    def _normalize(self, payload: Mapping[str, Any], url: str) -> list[Draw]:
        return normalize_caixa(
            self.spec,
            payload,
            source_url=url,
            collected_at=utcnow(),
            provider=PROVIDER,
        )


def _contest_number(payload: Mapping[str, Any], *, spec: LotterySpec) -> int | None:
    value = payload.get("numero")
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        _LOG.debug(
            "payload without a usable contest number",
            extra={"context": {"lottery": spec.slug, "value": value}},
        )
        return None


__all__ = ["CAIXA_BASE_URL", "PROVIDER", "CaixaCollector"]
