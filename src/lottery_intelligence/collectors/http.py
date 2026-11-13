"""HTTP client with retries, exponential backoff, jitter and politeness delay.

Every external call in the project goes through :class:`HttpClient`, which gives
one place to enforce timeout, retry policy, rate limiting and observability.
Tests inject a fake session and a fake clock, so the retry logic is verified
without touching the network.
"""

from __future__ import annotations

import json
import random
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import requests

from ..exceptions import ParseError, SourceUnavailableError
from ..logging import get_logger

_LOG = get_logger(__name__)

#: Status codes worth retrying: transient server errors and rate limiting.
RETRYABLE_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})

#: Fraction of the backoff delay added as jitter, to avoid synchronized retries.
JITTER_RATIO = 0.25


@dataclass(frozen=True)
class HttpResponse:
    """A transport-level response, decoupled from ``requests``."""

    url: str
    status_code: int
    content: bytes
    headers: Mapping[str, str]
    elapsed_ms: float

    @property
    def text(self) -> str:
        """Decoded body.

        Sources disagree on encoding: the Caixa API is UTF-8, some community
        mirrors are Latin-1, and some responses omit the charset entirely. We
        try UTF-8 first (the web default) and fall back to Latin-1, which never
        fails, instead of trusting a guessed header.
        """
        for encoding in ("utf-8", "latin-1"):
            try:
                return self.content.decode(encoding)
            except UnicodeDecodeError:
                continue
        return self.content.decode("utf-8", errors="replace")

    def json(self) -> Any:
        """Parse the body as JSON.

        Raises:
            ParseError: if the body is not valid JSON.
        """
        try:
            return json.loads(self.text)
        except json.JSONDecodeError as error:
            raise ParseError(
                f"invalid JSON from {self.url}",
                context={"url": self.url, "status": self.status_code, "error": str(error)},
            ) from error


class HttpClient:
    """Blocking HTTP GET client with a conservative retry policy."""

    def __init__(
        self,
        *,
        timeout: float = 20.0,
        max_retries: int = 3,
        backoff: float = 1.5,
        min_interval: float = 1.0,
        user_agent: str = "lottery-intelligence",
        session: Any | None = None,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        random_source: Callable[[], float] = random.random,
    ) -> None:
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.min_interval = min_interval
        self._session = session or requests.Session()
        self._session.headers.update({"User-Agent": user_agent, "Accept": "application/json"})
        self._sleep = sleep
        self._monotonic = monotonic
        self._random = random_source
        self._last_request_at: float | None = None

    def get(self, url: str, *, params: Mapping[str, Any] | None = None) -> HttpResponse:
        """Perform a GET request, retrying transient failures.

        Raises:
            SourceUnavailableError: on non-retryable status or exhausted retries.
        """
        attempts = self.max_retries + 1
        last_error = "no attempt made"
        for attempt in range(attempts):
            self._throttle()
            started = self._monotonic()
            try:
                response = self._session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as error:
                last_error = f"{type(error).__name__}: {error}"
                _LOG.warning(
                    "http request failed",
                    extra={"context": {"url": url, "attempt": attempt + 1, "error": last_error}},
                )
                if attempt + 1 >= attempts:
                    break
                self._sleep(self._delay(attempt))
                continue

            elapsed_ms = (self._monotonic() - started) * 1000
            self._last_request_at = self._monotonic()
            status = int(response.status_code)
            if status == 200:
                _LOG.debug(
                    "http ok",
                    extra={
                        "context": {
                            "url": url,
                            "status": status,
                            "elapsed_ms": round(elapsed_ms, 1),
                        }
                    },
                )
                return HttpResponse(
                    url=url,
                    status_code=status,
                    content=response.content,
                    headers=dict(response.headers),
                    elapsed_ms=elapsed_ms,
                )
            last_error = f"HTTP {status}"
            if status not in RETRYABLE_STATUS:
                raise SourceUnavailableError(
                    f"unexpected HTTP status {status} for {url}",
                    context={"url": url, "status": status},
                )
            if attempt + 1 >= attempts:
                break
            delay = self._delay(attempt, response.headers.get("Retry-After"))
            _LOG.warning(
                "http retrying",
                extra={
                    "context": {
                        "url": url,
                        "status": status,
                        "attempt": attempt + 1,
                        "delay_s": delay,
                    }
                },
            )
            self._sleep(delay)

        raise SourceUnavailableError(
            f"request failed after {attempts} attempts: {url}",
            context={"url": url, "error": last_error, "attempts": attempts},
        )

    def close(self) -> None:
        """Release the underlying session."""
        close = getattr(self._session, "close", None)
        if callable(close):
            close()

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    # --------------------------------------------------------------- internals

    def _throttle(self) -> None:
        """Sleep just enough to respect the minimum interval between requests."""
        if self.min_interval <= 0 or self._last_request_at is None:
            return
        wait = self.min_interval - (self._monotonic() - self._last_request_at)
        if wait > 0:
            self._sleep(wait)

    def _delay(self, attempt: int, retry_after: str | None = None) -> float:
        """Exponential backoff with jitter, honouring ``Retry-After`` when sent."""
        if retry_after:
            try:
                return max(float(retry_after), 0.0)
            except ValueError:
                _LOG.debug(
                    "ignoring invalid Retry-After",
                    extra={"context": {"value": retry_after}},
                )
        base = self.backoff * (2.0**attempt)
        return base + base * self._random() * JITTER_RATIO


__all__ = ["RETRYABLE_STATUS", "HttpClient", "HttpResponse"]
