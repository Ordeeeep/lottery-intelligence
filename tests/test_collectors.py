"""Tests for the concrete collectors: URL building, archiving and caching."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from lottery_intelligence.collectors.base import build_collector
from lottery_intelligence.collectors.caixa import CAIXA_BASE_URL, CaixaCollector
from lottery_intelligence.collectors.http import HttpResponse
from lottery_intelligence.collectors.mirror import MIRROR_BASE_URL, MirrorCollector
from lottery_intelligence.collectors.raw_store import RawStore
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.exceptions import ConfigurationError, ParseError

FIXTURES = Path(__file__).parent / "fixtures"


class StubClient:
    """Returns one canned payload per call and records the URLs."""

    def __init__(
        self, payload: dict[str, object] | None = None, *, content: bytes | None = None
    ) -> None:
        self.calls: list[str] = []
        body = json.dumps(payload or {}).encode("utf-8") if content is None else content
        self._content = body

    def get(self, url: str) -> HttpResponse:
        self.calls.append(url)
        return HttpResponse(
            url=url, status_code=200, content=self._content, headers={}, elapsed_ms=1.0
        )


def fixture_bytes(name: str) -> bytes:
    return (FIXTURES / f"{name}.json").read_bytes()


def test_caixa_urls(catalog: Mapping[str, LotterySpec]) -> None:
    collector = CaixaCollector(catalog["mega-sena"], client=StubClient())
    assert collector.url_for() == f"{CAIXA_BASE_URL}/megasena"
    assert collector.url_for(3084) == f"{CAIXA_BASE_URL}/megasena/3084"


def test_caixa_fetch_latest_normalizes_and_archives(
    catalog: Mapping[str, LotterySpec], tmp_path: Path
) -> None:
    client = StubClient(content=fixture_bytes("megasena"))
    store = RawStore(tmp_path)
    collector = CaixaCollector(catalog["mega-sena"], client=client, raw_store=store)

    draws = collector.fetch_latest()

    assert draws[0].contest == 3084
    assert store.exists("caixa", "mega-sena", 3084)
    archived = json.loads(store.load("caixa", "mega-sena", 3084) or b"{}")
    assert archived["numero"] == 3084
    assert len(client.calls) == 1


def test_caixa_second_fetch_uses_the_archive(
    catalog: Mapping[str, LotterySpec], tmp_path: Path
) -> None:
    client = StubClient(content=fixture_bytes("megasena"))
    collector = CaixaCollector(catalog["mega-sena"], client=client, raw_store=RawStore(tmp_path))
    collector.fetch_latest()
    calls_after_first = len(client.calls)

    draws = collector.fetch_contest(3084)

    assert draws[0].numbers == (6, 14, 22, 30, 31, 37)
    assert len(client.calls) == calls_after_first, "archived payload must skip the network"


def test_caixa_force_refetches(catalog: Mapping[str, LotterySpec], tmp_path: Path) -> None:
    client = StubClient(content=fixture_bytes("megasena"))
    collector = CaixaCollector(catalog["mega-sena"], client=client, raw_store=RawStore(tmp_path))
    collector.fetch_latest()
    collector.fetch_contest(3084, force=True)
    assert len(client.calls) == 2


def test_caixa_rejects_payload_for_another_contest(
    catalog: Mapping[str, LotterySpec],
) -> None:
    collector = CaixaCollector(
        catalog["mega-sena"], client=StubClient(content=fixture_bytes("megasena"))
    )
    with pytest.raises(ParseError, match="when 1 was requested"):
        collector.fetch_contest(1)


def test_mirror_urls(catalog: Mapping[str, LotterySpec]) -> None:
    collector = MirrorCollector(catalog["super-sete"], client=StubClient())
    assert collector.url_for() == f"{MIRROR_BASE_URL}/supersete/latest"
    assert collector.url_for(921) == f"{MIRROR_BASE_URL}/supersete/921"


def test_mirror_fetch_latest(catalog: Mapping[str, LotterySpec], tmp_path: Path) -> None:
    store = RawStore(tmp_path)
    collector = MirrorCollector(
        catalog["super-sete"],
        client=StubClient(content=fixture_bytes("supersete")),
        raw_store=store,
    )
    draws = collector.fetch_latest()
    assert draws[0].numbers == (1, 1, 9, 7, 2, 6, 0)
    assert store.exists("loteriascaixa-api", "super-sete", 921)


def test_build_collector_selects_provider(catalog: Mapping[str, LotterySpec]) -> None:
    client = StubClient()
    assert isinstance(build_collector(catalog["mega-sena"], client=client), CaixaCollector)
    assert isinstance(build_collector(catalog["super-sete"], client=client), MirrorCollector)


def test_build_collector_rejects_unknown_provider(catalog: Mapping[str, LotterySpec]) -> None:
    unknown = catalog["mega-sena"].model_copy(update={"provider": "inexistente"})
    with pytest.raises(ConfigurationError, match="unknown provider"):
        build_collector(unknown, client=StubClient())


def test_super_sete_catalog_uses_the_mirror(catalog: Mapping[str, LotterySpec]) -> None:
    assert catalog["super-sete"].provider == "loteriascaixa-api"
    assert catalog["mega-sena"].provider == "caixa"


def test_archived_payload_is_decoded_with_latin1_fallback(
    catalog: Mapping[str, LotterySpec], tmp_path: Path
) -> None:
    store = RawStore(tmp_path)
    payload = {
        "numero": 5,
        "dataApuracao": "01/01/2020",
        "listaDezenas": ["01", "02", "03", "04", "05", "06"],
        "localSorteio": "Espaço da Sorte",
    }
    store.save("caixa", "mega-sena", 5, json.dumps(payload, ensure_ascii=False).encode("latin-1"))
    collector = CaixaCollector(catalog["mega-sena"], client=StubClient(), raw_store=store)
    assert collector.fetch_contest(5)[0].contest == 5
