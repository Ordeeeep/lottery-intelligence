"""CLI ``ml`` tests."""

from __future__ import annotations

import json
import random
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import pytest

from lottery_intelligence.cli import main
from lottery_intelligence.database.engine import Database
from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.settings import clear_settings_cache


def make_draws(count: int = 120) -> list[Draw]:
    rng = random.Random(42)
    universe = list(range(1, 61))
    return [
        Draw(
            lottery="mega-sena",
            contest=index + 1,
            draw_date=date(2020, 1, 1) + timedelta(days=7 * index),
            numbers=tuple(sorted(rng.sample(universe, 6))),
            source="caixa",
        )
        for index in range(count)
    ]


def build_database(path: Path, *, with_data: bool) -> str:
    url = f"sqlite+pysqlite:///{path.as_posix()}"
    database = Database.from_url(url)
    database.create_schema()
    if with_data:
        database.repository().upsert(make_draws())
    database.dispose()
    return url


@pytest.fixture()
def database_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    url = build_database(tmp_path / "ml.db", with_data=True)
    monkeypatch.setenv("LI_DATABASE_URL", url)
    clear_settings_cache()
    try:
        yield url
    finally:
        clear_settings_cache()


@pytest.fixture()
def empty_database_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    url = build_database(tmp_path / "empty.db", with_data=False)
    monkeypatch.setenv("LI_DATABASE_URL", url)
    clear_settings_cache()
    try:
        yield url
    finally:
        clear_settings_cache()


def test_ml_json_output(database_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "ml",
            "--lottery",
            "mega-sena",
            "--models",
            "random,frequency",
            "--test-draws",
            "40",
            "--json",
        ]
    )
    assert code == 0

    payload = json.loads(capsys.readouterr().out)
    assert len(payload) == 2
    assert {item["model"] for item in payload} == {"random", "frequency"}
    for item in payload:
        assert item["test_draws"] == 40
        assert item["expected_hits"] == pytest.approx(0.6)
        assert item["verdict"] in {
            "compatível com o acaso",
            "acima do esperado",
            "abaixo do esperado",
        }


def test_ml_table_output(database_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["ml", "--lottery", "mega-sena", "--models", "random", "--test-draws", "40"])
    assert code == 0

    out = capsys.readouterr().out
    assert "MODEL" in out
    assert "random" in out
    assert "Walk-forward" in out
    assert "Nada aqui prevê sorteios" in out


def test_ml_accepts_every_default_model(
    database_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["ml", "--lottery", "mega-sena", "--test-draws", "30", "--json"])
    assert code == 0

    payload = json.loads(capsys.readouterr().out)
    assert {item["model"] for item in payload} == {
        "random",
        "frequency",
        "recent",
        "cold",
        "logistic",
    }


def test_ml_rejects_unknown_model(database_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["ml", "--lottery", "mega-sena", "--models", "magic"]) == 1
    assert "unknown model" in capsys.readouterr().err


def test_ml_without_data_fails_with_hint(
    empty_database_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["ml", "--lottery", "mega-sena"]) == 1
    assert "collect --lottery mega-sena" in capsys.readouterr().err


def test_ml_rejects_unknown_lottery(database_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["ml", "--lottery", "inexistente"]) == 1
    assert "Unknown lottery" in capsys.readouterr().err
