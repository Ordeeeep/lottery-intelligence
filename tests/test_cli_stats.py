"""CLI ``stats`` tests, backed by a temporary SQLite database."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import pytest

from lottery_intelligence.cli import main
from lottery_intelligence.database.engine import Database
from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.settings import clear_settings_cache

MEGA_DRAWS = [
    (1, (1, 2, 3, 4, 5, 6)),
    (2, (1, 2, 3, 4, 5, 7)),
    (3, (2, 3, 4, 5, 6, 8)),
    (4, (1, 3, 5, 7, 9, 11)),
]


def make_draws() -> list[Draw]:
    return [
        Draw(
            lottery="mega-sena",
            contest=contest,
            draw_date=date(2020, 1, 1) + timedelta(days=7 * contest),
            numbers=numbers,
            source="caixa",
        )
        for contest, numbers in MEGA_DRAWS
    ]


@pytest.fixture()
def database_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    url = f"sqlite+pysqlite:///{(tmp_path / 'cli.db').as_posix()}"
    monkeypatch.setenv("LI_DATABASE_URL", url)
    clear_settings_cache()
    database = Database.from_url(url)
    database.create_schema()
    database.repository().upsert(make_draws())
    database.dispose()
    try:
        yield url
    finally:
        clear_settings_cache()


@pytest.fixture()
def empty_database_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    url = f"sqlite+pysqlite:///{(tmp_path / 'empty.db').as_posix()}"
    monkeypatch.setenv("LI_DATABASE_URL", url)
    clear_settings_cache()
    database = Database.from_url(url)
    database.create_schema()
    database.dispose()
    try:
        yield url
    finally:
        clear_settings_cache()


def test_stats_prints_a_report(database_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["stats", "--lottery", "mega-sena"]) == 0
    out = capsys.readouterr().out
    assert "Mega-Sena" in out
    assert "4 sorteios" in out
    assert "Frequência" in out
    assert "Atraso" in out
    assert "Pares/ímpares" in out
    assert "Faixas numéricas" in out
    assert "Somas" in out
    assert "Observado × esperado" in out


def test_stats_json_is_parseable(database_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["stats", "--lottery", "mega-sena", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["lottery"] == "mega-sena"
    assert payload["draws"] == 4
    assert payload["period"]["first_contest"] == 1
    # With these four draws, 3 and 5 appear four times; ties break by number.
    assert payload["frequency"]["top"][0]["number"] == 3
    assert payload["frequency"]["top"][0]["count"] == 4


def test_stats_window_limits_the_history(
    database_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["stats", "--lottery", "mega-sena", "--window", "2", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["draws"] == 2
    assert payload["period"]["first_contest"] == 3


def test_stats_without_data_fails_with_hint(
    empty_database_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["stats", "--lottery", "mega-sena"]) == 1
    err = capsys.readouterr().err
    assert "collect --lottery mega-sena" in err


def test_stats_rejects_unknown_lottery(
    database_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["stats", "--lottery", "inexistente"]) == 1
    assert "Unknown lottery" in capsys.readouterr().err


def test_stats_parser_requires_lottery() -> None:
    from lottery_intelligence.cli import build_parser

    with pytest.raises(SystemExit):
        build_parser().parse_args(["stats"])
