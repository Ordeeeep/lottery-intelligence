"""Opt-in contract tests against the real sources.

They are excluded from the default run (`pytest -m "not network"`) so CI never
depends on the availability of a third-party service. Run them on demand with:

    pytest -m network
"""

from __future__ import annotations

from collections.abc import Mapping

import pytest

from lottery_intelligence.collectors.caixa import CaixaCollector
from lottery_intelligence.collectors.http import HttpClient
from lottery_intelligence.collectors.mirror import MirrorCollector
from lottery_intelligence.domain.spec import LotterySpec

pytestmark = pytest.mark.network


@pytest.fixture()
def client() -> HttpClient:
    with HttpClient(min_interval=0.0, max_retries=2, timeout=30) as http:
        yield http


def test_caixa_latest_mega_sena_is_parseable(
    catalog: Mapping[str, LotterySpec], client: HttpClient
) -> None:
    draws = CaixaCollector(catalog["mega-sena"], client=client).fetch_latest()
    assert len(draws) == 1
    assert draws[0].contest > 3000
    assert len(draws[0].numbers) == 6


def test_caixa_historical_contest_one_is_available(
    catalog: Mapping[str, LotterySpec], client: HttpClient
) -> None:
    draws = CaixaCollector(catalog["mega-sena"], client=client).fetch_contest(1)
    assert draws[0].contest == 1
    assert draws[0].draw_date.year == 1996


def test_mirror_latest_super_sete_is_parseable(
    catalog: Mapping[str, LotterySpec], client: HttpClient
) -> None:
    draws = MirrorCollector(catalog["super-sete"], client=client).fetch_latest()
    assert len(draws) == 1
    assert len(draws[0].numbers) == 7
    assert all(0 <= number <= 9 for number in draws[0].numbers)
