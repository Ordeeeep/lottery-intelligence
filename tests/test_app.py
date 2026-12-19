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
PAGES = [
    ("Visão geral", "Dashboard"),
    ("Frequência", "Frequência"),
    ("Atrasos", "Atrasos"),
    ("Distribuições", "Distribuições"),
    ("Períodos", "Períodos"),
    ("Gerar jogos", "Gerador e conferência"),
    ("Machine Learning", "Machine Learning"),
    ("Base de dados", "Base de dados"),
    ("Configurações", "Configurações"),
]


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

    monkeypatch.setenv("LI_AUTO_REFRESH", "0")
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


def _nav_button(instance: AppTest, page_key: str):
    target_key = f"li_nav_{page_key}"
    for button in instance.sidebar.button:
        if button.key == target_key:
            return button
    raise AssertionError(f"sidebar nav button {target_key!r} not found")


def test_dashboard_loads_without_exception(app: AppTest) -> None:
    assert not app.exception, f"dashboard raised: {app.exception}"
    assert "Lottery Intelligence" in _texts(app)


def test_disclaimer_is_visible_on_every_page(app: AppTest) -> None:
    for page_key, _label in PAGES:
        _nav_button(app, page_key).click()
        app.run()
        assert not app.exception, f"page {page_key!r} raised: {app.exception}"
        assert "Sorteios são aleatórios" in _texts(app), f"missing disclaimer on {page_key!r}"


def test_every_page_renders(app: AppTest) -> None:
    for page_key, _label in PAGES:
        _nav_button(app, page_key).click()
        app.run()
        assert not app.exception, f"page {page_key!r} raised: {app.exception}"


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
        _nav_button(instance, "Gerar jogos").click()
        instance.run()
        assert not instance.exception

        gen_buttons = [b for b in instance.button if "Gerar jogos" in b.label]
        assert gen_buttons, "submit button for generator not found"
        gen_buttons[0].click()
        instance.run()

        assert not instance.exception, f"generator raised: {instance.exception}"
        assert "jogo(s) gerado(s)" in _texts(instance)
    finally:
        clear_settings_cache()


def test_literal_search(app: AppTest) -> None:
    app.text_input(key="li_overview_search").set_value("[").run()
    assert not app.exception
    assert app.dataframe[0].value.empty


def test_controls_stay_in_sync(app: AppTest) -> None:
    _nav_button(app, "Configurações").click().run()
    app.radio(key="li_settings_theme").set_value("Claro").run()
    assert app.toggle(key="li_sidebar_theme_toggle").value
    app.selectbox(key="li_settings_window").select("100 últimos").run()
    assert app.selectbox(key="li_sidebar_window").value == "100 últimos"
    app.toggle(key="li_sidebar_theme_toggle").set_value(False).run()
    assert app.radio(key="li_settings_theme").value == "Escuro"
    assert not app.exception
