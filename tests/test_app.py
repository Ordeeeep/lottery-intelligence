"""Smoke tests for the Streamlit dashboard, using Streamlit's AppTest.

Each page is executed end to end against a temporary SQLite database: if a page
raises, the test fails with the page name in the message.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from lottery_intelligence.database.engine import Database
from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.registry import project_root
from lottery_intelligence.settings import clear_settings_cache

APP = project_root() / "app" / "dashboard" / "main.py"
PAGES = ["Visão geral", "Frequência", "Atrasos", "Distribuições", "Períodos", "Gerar jogos"]


def make_draws() -> list[Draw]:
    base = date(2024, 1, 1)
    numbers = [
        (1, 2, 3, 4, 5, 6),
        (1, 2, 3, 4, 5, 7),
        (2, 3, 4, 5, 6, 8),
        (1, 3, 5, 7, 9, 11),
        (4, 5, 6, 7, 8, 9),
        (10, 20, 30, 40, 50, 60),
    ]
    return [
        Draw(
            lottery="mega-sena",
            contest=index + 1,
            draw_date=base + timedelta(days=7 * index),
            numbers=values,
            source="caixa",
        )
        for index, values in enumerate(numbers)
    ]


def build_app(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *, with_data: bool) -> AppTest:
    url = f"sqlite+pysqlite:///{(tmp_path / 'dashboard.db').as_posix()}"
    database = Database.from_url(url)
    database.create_schema()
    if with_data:
        database.repository().upsert(make_draws())
    database.dispose()

    monkeypatch.setenv("LI_DATABASE_URL", url)
    clear_settings_cache()
    instance = AppTest.from_file(str(APP), default_timeout=120)
    instance.run()
    return instance


@pytest.fixture()
def app(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[AppTest]:
    instance = build_app(monkeypatch, tmp_path, with_data=True)
    try:
        yield instance
    finally:
        clear_settings_cache()


def _texts(instance: AppTest) -> str:
    """Every visible text element, so assertions never miss where it was rendered."""
    collections = (
        instance.markdown,
        instance.caption,
        instance.warning,
        instance.info,
        instance.error,
        instance.success,
        instance.subheader,
        instance.title,
        instance.text,
    )
    return "\n".join(str(element.value) for collection in collections for element in collection)


def test_dashboard_loads_without_exception(app: AppTest) -> None:
    assert not app.exception, f"dashboard raised: {app.exception}"
    assert app.title or "Lottery Intelligence" in _texts(app)


def test_disclaimer_is_visible_on_every_page(app: AppTest) -> None:
    for page in PAGES:
        app.sidebar.radio[0].set_value(page)
        app.run()
        assert not app.exception, f"page {page!r} raised: {app.exception}"
        assert "Sorteios são aleatórios" in _texts(app), f"missing disclaimer on {page!r}"


def test_every_page_renders(app: AppTest) -> None:
    for page in PAGES:
        app.sidebar.radio[0].set_value(page)
        app.run()
        assert not app.exception, f"page {page!r} raised: {app.exception}"


def test_only_lotteries_with_data_are_offered(app: AppTest) -> None:
    options = app.sidebar.selectbox[0].options
    assert options == ["Mega-Sena"]


def test_empty_database_shows_guidance(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    instance = build_app(monkeypatch, tmp_path, with_data=False)
    try:
        assert not instance.exception
        assert "Nenhum dado no banco" in _texts(instance)
    finally:
        clear_settings_cache()


def test_generator_page_saves_tickets(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    instance = build_app(monkeypatch, tmp_path, with_data=True)
    try:
        instance.sidebar.radio[0].set_value("Gerar jogos")
        instance.run()
        assert not instance.exception

        button = instance.button[0]
        button.click()
        instance.run()

        assert not instance.exception, f"generator raised: {instance.exception}"
        assert "jogo(s) gerado(s)" in _texts(instance)
    finally:
        clear_settings_cache()


def test_uninitialized_database_shows_setup(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("LI_DATABASE_URL", f"sqlite:///{(tmp_path / 'new.db').as_posix()}")
    instance = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not instance.exception
    assert "lottery-intel db init" in _texts(instance)
