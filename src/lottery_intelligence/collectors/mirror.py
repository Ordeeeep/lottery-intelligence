"""Community mirror collector, used for Super Sete.

The official API returns HTTP 500 for Super Sete (verified on 2026-11-12), so the
modality is configured with ``provider: loteriascaixa-api`` in the catalog. The
mirror's schema differs from the Caixa one and is decoded defensively: its body
is UTF-8 but often served without a charset, and several fields are strings.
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
from .normalizer import normalize_mirror
from .raw_store import RawStore

_LOG = get_logger(__name__)

#: Base URL of the community mirror.
MIRROR_BASE_URL = "https://loteriascaixa-api.herokuapp.com/api"

PROVIDER = "loteriascaixa-api"


class MirrorCollector:
    """Collector for the community mirror used by Super Sete."""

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
        base = f"{MIRROR_BASE_URL}/{self.spec.provider_slug}"
        return f"{base}/latest" if contest is None else f"{base}/{contest}"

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
        returned = _contest_number(payload)
        if contest is not None and returned is not None and returned != contest:
            raise ParseError(
                f"{self.spec.slug}: mirror returned contest {returned} "
                f"when {contest} was requested",
                context={"lottery": self.spec.slug, "requested": contest, "returned": returned},
            )
        if self._raw_store is not None and returned is not None:
            self._raw_store.save(PROVIDER, self.spec.slug, returned, response.content)
        return payload, url

    def _normalize(self, payload: Mapping[str, Any], url: str) -> list[Draw]:
        return normalize_mirror(
            self.spec,
            payload,
            source_url=url,
            collected_at=utcnow(),
            provider=PROVIDER,
        )


def _contest_number(payload: Mapping[str, Any]) -> int | None:
    value = payload.get("concurso")
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        _LOG.debug("mirror payload without concurso", extra={"context": {"value": value}})
        return None


__all__ = ["MIRROR_BASE_URL", "PROVIDER", "MirrorCollector"]
