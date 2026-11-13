"""Collection layer: fetch contest results from external sources.

Public API:

* :class:`~lottery_intelligence.collectors.http.HttpClient` -- polite HTTP client
  with retries, backoff and rate limiting.
* :func:`~lottery_intelligence.collectors.base.build_collector` -- picks the
  adapter declared by the lottery catalog (``provider:``).
* :class:`~lottery_intelligence.collectors.service.CollectionService` -- backfill,
  incremental update, resume and reporting.
* :class:`~lottery_intelligence.collectors.sinks.DrawSink` -- persistence
  contract, implemented today by ``JsonlDrawSink`` and by the database
  repository in Etapa 4.

Design rule: collectors never write to the database. They return validated
``Draw`` objects; persistence is the job of the sink.
"""

from __future__ import annotations

from .base import Collector, build_collector, decode_json, utcnow
from .caixa import CAIXA_BASE_URL, CaixaCollector
from .http import HttpClient, HttpResponse
from .mirror import MIRROR_BASE_URL, MirrorCollector
from .normalizer import normalize_caixa, normalize_mirror
from .raw_store import RawStore
from .service import CollectionReport, CollectionService, Failure
from .sinks import DrawSink, JsonlDrawSink

__all__ = [
    "CAIXA_BASE_URL",
    "MIRROR_BASE_URL",
    "CaixaCollector",
    "CollectionReport",
    "CollectionService",
    "Collector",
    "DrawSink",
    "Failure",
    "HttpClient",
    "HttpResponse",
    "JsonlDrawSink",
    "MirrorCollector",
    "RawStore",
    "build_collector",
    "decode_json",
    "normalize_caixa",
    "normalize_mirror",
    "utcnow",
]
