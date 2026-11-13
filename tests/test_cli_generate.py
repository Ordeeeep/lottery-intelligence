"""CLI ``generate`` tests."""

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

STRATEGY_NAMES = {
    "random",
    "frequency",
    "balanced",
    "spread",
    "sum",
    "anticluster",
    "custom",
}


def test_generate_prints_tickets(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["generate", "--lottery", "mega-sena", "-n", "3", "--seed", "42"]) == 0

    out = capsys.readouterr().out
    assert "Mega-Sena" in out
    assert "semente: 42" in out
    assert "Sorteios são eventos aleatórios" in out
    assert out.count("soma") == 3


def test_generate_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["generate", "--lottery", "mega-sena", "-n", "2", "--seed", "7", "--json"]) == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["count"] == 2
    assert payload["strategy"] == "random"
    assert payload["seed"] == 7
    assert len(payload["tickets"]) == 2
    for ticket in payload["tickets"]:
        assert ticket["odds"] + ticket["evens"] == 6
        assert len(set(ticket["numbers"])) == 6


def test_generate_honours_constraints(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "generate",
            "--lottery",
            "mega-sena",
            "-n",
            "3",
            "--seed",
            "1",
            "--require",
            "5,10",
            "--exclude",
            "1",
            "--json",
        ]
    )
    assert code == 0

    payload = json.loads(capsys.readouterr().out)
    for ticket in payload["tickets"]:
        assert {5, 10} <= set(ticket["numbers"])
        assert 1 not in ticket["numbers"]


def test_generate_sum_window(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "generate",
            "--lottery",
            "mega-sena",
            "-n",
            "3",
            "--seed",
            "2",
            "--strategy",
            "sum",
            "--sum-min",
            "150",
            "--sum-max",
            "210",
            "--json",
        ]
    )
    assert code == 0

    payload = json.loads(capsys.readouterr().out)
    for ticket in payload["tickets"]:
        assert 150 <= ticket["sum"] <= 210


def test_generate_compare_prints_every_strategy(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["generate", "--lottery", "mega-sena", "-n", "5", "--seed", "3", "--compare"]) == 0

    out = capsys.readouterr().out
    for name in STRATEGY_NAMES:
        assert name in out
    assert "mesmo espaço amostral" in out
    assert "Sorteios são eventos aleatórios" in out


def test_generate_compare_json(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        ["generate", "--lottery", "mega-sena", "-n", "3", "--seed", "3", "--compare", "--json"]
    )
    assert code == 0

    rows = json.loads(capsys.readouterr().out)
    assert len(rows) == 7
    assert {row["strategy"] for row in rows} == STRATEGY_NAMES
    assert all(row["games"] == 3 for row in rows)


def test_generate_rejects_invalid_number(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["generate", "--lottery", "mega-sena", "--require", "abc"]) == 1
    assert "--require" in capsys.readouterr().err


def test_generate_rejects_unknown_lottery(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["generate", "--lottery", "inexistente"]) == 1
    assert "Unknown lottery" in capsys.readouterr().err


def test_frequency_warns_without_history(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        ["generate", "--lottery", "mega-sena", "--strategy", "frequency", "-n", "1", "--seed", "5"]
    )
    assert code == 0
    assert "aviso" in capsys.readouterr().err


@pytest.fixture()
def history_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Super Sete history where digit 9 fills six of the seven columns."""
    url = f"sqlite+pysqlite:///{(tmp_path / 'generate.db').as_posix()}"
    monkeypatch.setenv("LI_DATABASE_URL", url)
    clear_settings_cache()

    draws = [
        Draw(
            lottery="super-sete",
            contest=index + 1,
            draw_date=date(2020, 10, 2) + timedelta(days=7 * index),
            numbers=(9, 9, 9, 9, 9, 9, index % 10),
            source="loteriascaixa-api",
        )
        for index in range(12)
    ]
    database = Database.from_url(url)
    database.create_schema()
    database.repository().upsert(draws)
    database.dispose()
    try:
        yield url
    finally:
        clear_settings_cache()


def test_from_history_uses_stored_frequencies(
    history_db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(
        [
            "generate",
            "--lottery",
            "super-sete",
            "--strategy",
            "frequency",
            "-n",
            "5",
            "--seed",
            "9",
            "--from-history",
            "--json",
        ]
    )
    assert code == 0
    captured = capsys.readouterr()
    assert "aviso" not in captured.err, "history was available, so no fallback warning"

    payload = json.loads(captured.out)
    nines = [ticket["numbers"].count(9) for ticket in payload["tickets"]]
    # With 9 filling six columns per draw, weighted sampling must strongly prefer it;
    # a uniform sampler would average 0.7 nines per ticket.
    assert min(nines) >= 4
    assert max(nines) >= 6
