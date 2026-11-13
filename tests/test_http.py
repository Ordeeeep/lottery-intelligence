"""Tests for the HTTP client: retries, backoff, rate limiting and decoding."""

from __future__ import annotations

import json

import pytest
import requests

from lottery_intelligence.collectors.http import HttpClient
from lottery_intelligence.exceptions import ParseError, SourceUnavailableError


class FakeResponse:
    def __init__(
        self,
        status_code: int = 200,
        content: bytes = b"{}",
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status_code = status_code
        self.content = content
        self.headers = headers or {}


class FakeSession:
    """Records calls and replays a scripted list of responses (or exceptions)."""

    def __init__(self, script: list[FakeResponse | Exception]) -> None:
        self.script = list(script)
        self.calls: list[str] = []
        self.headers: dict[str, str] = {}

    def get(self, url: str, params: object = None, timeout: float | None = None) -> FakeResponse:
        self.calls.append(url)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def close(self) -> None:
        return None


class FakeClock:
    def __init__(self) -> None:
        self.value = 0.0

    def __call__(self) -> float:
        self.value += 0.001
        return self.value


def make_client(
    script: list[FakeResponse | Exception],
    *,
    sleeps: list[float] | None = None,
    max_retries: int = 3,
    min_interval: float = 0.0,
) -> tuple[HttpClient, FakeSession]:
    session = FakeSession(script)
    client = HttpClient(
        session=session,
        sleep=(sleeps if sleeps is not None else []).append,
        monotonic=FakeClock(),
        random_source=lambda: 0.0,
        max_retries=max_retries,
        backoff=1.0,
        min_interval=min_interval,
    )
    return client, session


def test_get_returns_response_and_parses_json() -> None:
    client, session = make_client([FakeResponse(content=b'{"numero": 3084}')])
    response = client.get("https://example.test/x")
    assert response.status_code == 200
    assert response.json() == {"numero": 3084}
    assert session.calls == ["https://example.test/x"]


def test_text_prefers_utf8_then_falls_back_to_latin1() -> None:
    utf8 = FakeResponse(content="ação".encode())
    latin1 = FakeResponse(content="ação".encode("latin-1"))
    client, _ = make_client([utf8, latin1])
    assert client.get("u1").text == "ação"
    assert client.get("u2").text == "ação"


def test_non_retryable_status_fails_fast() -> None:
    client, session = make_client([FakeResponse(status_code=404)])
    with pytest.raises(SourceUnavailableError, match="404"):
        client.get("https://example.test/missing")
    assert len(session.calls) == 1, "a 404 must not be retried"


def test_transient_error_is_retried_then_succeeds() -> None:
    sleeps: list[float] = []
    client, session = make_client(
        [FakeResponse(status_code=503), FakeResponse(content=b"{}")], sleeps=sleeps
    )
    response = client.get("https://example.test/flaky")
    assert response.status_code == 200
    assert len(session.calls) == 2
    assert sleeps and sleeps[0] == pytest.approx(1.0)


def test_retries_are_exhausted_with_a_clear_error() -> None:
    client, session = make_client([FakeResponse(status_code=503)] * 3, max_retries=2)
    with pytest.raises(SourceUnavailableError, match="after 3 attempts"):
        client.get("https://example.test/down")
    assert len(session.calls) == 3


def test_retry_after_header_is_honoured() -> None:
    sleeps: list[float] = []
    client, _ = make_client(
        [FakeResponse(status_code=429, headers={"Retry-After": "5"}), FakeResponse()],
        sleeps=sleeps,
    )
    client.get("https://example.test/limited")
    assert sleeps == [pytest.approx(5.0)]


def test_invalid_retry_after_falls_back_to_backoff() -> None:
    sleeps: list[float] = []
    client, _ = make_client(
        [FakeResponse(status_code=429, headers={"Retry-After": "soon"}), FakeResponse()],
        sleeps=sleeps,
    )
    client.get("https://example.test/limited")
    assert sleeps == [pytest.approx(1.0)]


def test_connection_errors_are_retried() -> None:
    sleeps: list[float] = []
    client, session = make_client([requests.Timeout("slow"), FakeResponse()], sleeps=sleeps)
    assert client.get("https://example.test/slow").status_code == 200
    assert len(session.calls) == 2
    assert sleeps


def test_persistent_connection_error_raises() -> None:
    client, _ = make_client([requests.ConnectionError("down")] * 2, max_retries=1)
    with pytest.raises(SourceUnavailableError, match="after 2 attempts"):
        client.get("https://example.test/down")


def test_minimum_interval_between_requests() -> None:
    sleeps: list[float] = []
    client, _ = make_client([FakeResponse(), FakeResponse()], sleeps=sleeps, min_interval=1.0)
    client.get("https://example.test/a")
    client.get("https://example.test/b")
    assert sleeps and sleeps[0] > 0.9, "second call must wait for the politeness interval"


def test_invalid_json_raises_parse_error() -> None:
    client, _ = make_client([FakeResponse(content=b"<html>not json</html>")])
    with pytest.raises(ParseError, match="invalid JSON"):
        client.get("https://example.test/html").json()


def test_session_headers_carry_user_agent() -> None:
    session = FakeSession([FakeResponse()])
    HttpClient(session=session, user_agent="lottery-intelligence-test", sleep=lambda _: None)
    assert session.headers["User-Agent"] == "lottery-intelligence-test"
    assert session.headers["Accept"] == "application/json"


def test_client_is_a_context_manager() -> None:
    client, _ = make_client([])
    with client as entered:
        assert entered is client


def test_json_payload_roundtrip_with_accents() -> None:
    payload = {"nomeTimeCoracaoMesSorte": "Fortaleza"}
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    client, _ = make_client([FakeResponse(content=body)])
    assert client.get("u").json()["nomeTimeCoracaoMesSorte"] == "Fortaleza"
