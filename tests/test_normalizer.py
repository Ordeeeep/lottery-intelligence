"""Tests for payload normalization, using real payloads captured from the sources."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from lottery_intelligence.collectors.normalizer import normalize_caixa, normalize_mirror
from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.exceptions import InvalidDrawError, ParseError

FIXTURES = Path(__file__).parent / "fixtures"

#: fixture name -> (catalog slug, expected draws per contest)
CASES = [
    ("megasena", "mega-sena", 1),
    ("lotofacil", "lotofacil", 1),
    ("quina", "quina", 1),
    ("lotomania", "lotomania", 1),
    ("duplasena", "dupla-sena", 2),
    ("timemania", "timemania", 1),
    ("diadesorte", "dia-de-sorte", 1),
    ("supersete", "super-sete", 1),
]


def load_fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def normalize(
    spec: LotterySpec, payload: Mapping[str, Any], *, url: str = "https://example.test"
) -> list[Draw]:
    if spec.provider == "loteriascaixa-api":
        return normalize_mirror(spec, payload, source_url=url)
    return normalize_caixa(spec, payload, source_url=url)


@pytest.mark.parametrize(("fixture", "slug", "expected_draws"), CASES)
def test_real_payload_normalizes_and_validates(
    catalog: Mapping[str, LotterySpec], fixture: str, slug: str, expected_draws: int
) -> None:
    spec = catalog[slug]
    draws = normalize(spec, load_fixture(fixture))

    assert len(draws) == expected_draws
    for index, draw in enumerate(draws):
        assert draw.lottery == slug
        assert draw.draw_index == index
        assert draw.contest >= 1
        assert len(draw.numbers) == spec.draw_size
        assert draw.draw_date <= date.today()
        draw.validate_against(spec)


def test_mega_sena_values(catalog: Mapping[str, LotterySpec]) -> None:
    url = "https://example.test/megasena/3084"
    draws = normalize(catalog["mega-sena"], load_fixture("megasena"), url=url)
    draw = draws[0]
    assert draw.contest == 3084
    assert draw.draw_date == date(2026, 11, 10)
    assert draw.numbers == (6, 14, 22, 30, 31, 37)
    assert draw.source == "caixa"
    assert draw.source_url == url


def test_dupla_sena_produces_two_draws(catalog: Mapping[str, LotterySpec]) -> None:
    draws = normalize(catalog["dupla-sena"], load_fixture("duplasena"))
    assert [draw.draw_index for draw in draws] == [0, 1]
    assert draws[0].numbers == (13, 16, 18, 21, 27, 28)
    assert draws[1].numbers == (3, 11, 16, 18, 32, 37)
    assert draws[0].contest == draws[1].contest


def test_timemania_extra_is_cleaned(catalog: Mapping[str, LotterySpec]) -> None:
    draws = normalize(catalog["timemania"], load_fixture("timemania"))
    assert draws[0].extras == {"time_coracao": "GUARANI /SP"}


def test_dia_de_sorte_month(catalog: Mapping[str, LotterySpec]) -> None:
    draws = normalize(catalog["dia-de-sorte"], load_fixture("diadesorte"))
    assert draws[0].extras == {"mes_sorte": "Janeiro"}


def test_lotteries_without_extras_stay_clean(catalog: Mapping[str, LotterySpec]) -> None:
    draws = normalize(catalog["mega-sena"], load_fixture("megasena"))
    assert draws[0].extras == {}


def test_super_sete_keeps_column_order(catalog: Mapping[str, LotterySpec]) -> None:
    draws = normalize(catalog["super-sete"], load_fixture("supersete"))
    assert draws[0].numbers == (1, 1, 9, 7, 2, 6, 0)
    assert draws[0].source == "loteriascaixa-api"


def test_month_is_normalized_to_title_case(catalog: Mapping[str, LotterySpec]) -> None:
    payload = {
        "numero": 10,
        "dataApuracao": "01/02/2020",
        "listaDezenas": ["01", "02", "03", "04", "05", "06", "07"],
        "nomeTimeCoracaoMesSorte": "JANEIRO",
    }
    draws = normalize(catalog["dia-de-sorte"], payload)
    assert draws[0].extras == {"mes_sorte": "Janeiro"}


def test_lotomania_accepts_zero(catalog: Mapping[str, LotterySpec]) -> None:
    numbers = [str(value) for value in range(20)]
    payload = {"numero": 1, "dataApuracao": "02/10/1999", "listaDezenas": numbers}
    draws = normalize(catalog["lotomania"], payload)
    assert draws[0].numbers[0] == 0


def test_missing_numbers_raises_parse_error(catalog: Mapping[str, LotterySpec]) -> None:
    with pytest.raises(ParseError, match="missing numbers"):
        normalize(catalog["mega-sena"], {"numero": 1, "dataApuracao": "01/01/2020"})


def test_invalid_date_raises_parse_error(catalog: Mapping[str, LotterySpec]) -> None:
    payload = {"numero": 1, "dataApuracao": "2020-01-01", "listaDezenas": ["01"]}
    with pytest.raises(ParseError, match="invalid draw date"):
        normalize(catalog["mega-sena"], payload)


def test_invalid_contest_raises_parse_error(catalog: Mapping[str, LotterySpec]) -> None:
    payload = {"numero": "abc", "dataApuracao": "01/01/2020", "listaDezenas": ["01"]}
    with pytest.raises(ParseError, match="numero"):
        normalize(catalog["mega-sena"], payload)


def test_wrong_number_of_dezenas_raises_invalid_draw(
    catalog: Mapping[str, LotterySpec],
) -> None:
    payload = {"numero": 1, "dataApuracao": "01/01/2020", "listaDezenas": ["01", "02"]}
    with pytest.raises(InvalidDrawError, match="expected 6 numbers"):
        normalize(catalog["mega-sena"], payload)


def test_missing_second_draw_raises_parse_error(catalog: Mapping[str, LotterySpec]) -> None:
    payload = {
        "numero": 1,
        "dataApuracao": "06/11/2001",
        "listaDezenas": ["01", "02", "03", "04", "05", "06"],
        "listaDezenasSegundoSorteio": None,
    }
    with pytest.raises(ParseError, match="listaDezenasSegundoSorteio"):
        normalize(catalog["dupla-sena"], payload)


def test_missing_required_extra_raises_parse_error(catalog: Mapping[str, LotterySpec]) -> None:
    payload = {
        "numero": 1,
        "dataApuracao": "01/03/2008",
        "listaDezenas": ["01", "02", "03", "04", "05", "06", "07"],
        "nomeTimeCoracaoMesSorte": "\x00\x00\x00",
    }
    with pytest.raises(ParseError, match="missing extra field"):
        normalize(catalog["timemania"], payload)


def test_mirror_missing_dezenas_raises_parse_error(catalog: Mapping[str, LotterySpec]) -> None:
    with pytest.raises(ParseError, match="dezenas"):
        normalize(catalog["super-sete"], {"concurso": 1, "data": "01/01/2020"})


def test_future_date_is_rejected(catalog: Mapping[str, LotterySpec]) -> None:
    payload = {
        "numero": 9999,
        "dataApuracao": "01/01/2999",
        "listaDezenas": ["01", "02", "03", "04", "05", "06"],
    }
    with pytest.raises(InvalidDrawError, match="future"):
        normalize(catalog["mega-sena"], payload)
