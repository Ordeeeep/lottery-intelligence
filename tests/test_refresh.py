"""Offline tests for automatic refresh on desktop and public sessions."""

from datetime import date
from threading import Event

import pytest

from app.dashboard import refresh
from lottery_intelligence.database.engine import Database
from lottery_intelligence.domain.draw import Draw


def draw(n):
    return Draw(
        lottery="mega-sena",
        contest=n,
        draw_date=date(2024, 1, n),
        numbers=(1, 2, 3, 4, 5, 6),
        source="caixa",
    )


class Feed:
    def fetch_latest(self):
        return [draw(3)]

    def fetch_contest(self, number):
        return [draw(number)]


@pytest.mark.parametrize("public", [True, False])
def test_incremental_resume_and_duplicates(tmp_path, monkeypatch, mega_sena, public):
    url = f"sqlite+pysqlite:///{(tmp_path / 'sync.db').as_posix()}"
    db = Database.from_url(url)
    db.create_schema()
    db.repository().upsert([draw(1)])
    service = refresh.Refresh(None if public else url, {"mega-sena": [draw(1)]})
    feed = Feed()
    monkeypatch.setattr(refresh, "build_collector", lambda *_a, **_kw: feed)
    try:
        with monkeypatch.context() as bad:
            bad.setattr(feed, "fetch_contest", lambda _n: [draw(3)])
            assert "Sem confirmação" in service.sync([mega_sena])
            assert db.repository().count_draws() == 1
            assert len(service.history["mega-sena"]) == 1
        assert "2 novo" in service.sync([mega_sena])
        assert "Sem novos" in service.sync([mega_sena])
        assert db.repository().count_draws() == (1 if public else 3)
        assert len(service.history["mega-sena"]) == (3 if public else 1)
    finally:
        db.dispose()


def test_concurrent_open_and_offline(monkeypatch, mega_sena):
    signal = Event()
    service = refresh.Refresh(None, {"mega-sena": [draw(1)]})

    def offline(*args, **kwargs):
        signal.wait(3)
        raise TimeoutError

    monkeypatch.setattr(refresh, "build_collector", offline)
    job = service.start([mega_sena])
    assert service.start([mega_sena]) is job
    signal.set()
    assert "Sem confirmação" in job.result(timeout=5)
    assert service.history["mega-sena"] == [draw(1)]


def test_session_refresh(tmp_path, monkeypatch):
    from pathlib import Path

    from streamlit.testing.v1 import AppTest

    url = f"sqlite+pysqlite:///{(tmp_path / 'panel.db').as_posix()}"
    db = Database.from_url(url)
    db.create_schema()
    db.repository().upsert([draw(1), draw(2)])
    monkeypatch.setenv("LI_DATABASE_URL", url)
    calls = []

    def source(*args, **kwargs):
        calls.append(1)
        return Feed()

    monkeypatch.setattr(refresh, "build_collector", source)
    try:
        app = AppTest.from_file(
            str(Path(__file__).resolve().parents[1] / "app/dashboard/main.py"), default_timeout=45
        ).run()
        refresh.shared(url).job.result(timeout=10)
        app.run()
        assert not app.exception
        assert db.repository().count_draws() == 3
        assert len(calls) == 1
        assert any("Concurso 3" in m.value for m in app.markdown)
        app.button(key="li_retry").click().run()
        refresh.shared(url).job.result(timeout=10)
        assert len(calls) == 2
    finally:
        db.dispose()


def test_secondary_provider(monkeypatch, mega_sena):
    class Unavailable:
        def fetch_latest(self):
            raise TimeoutError

    monkeypatch.setattr(refresh, "build_collector", lambda *_a, **_k: Unavailable())
    monkeypatch.setattr(refresh, "MirrorCollector", lambda *_a, **_k: Feed())
    service = refresh.Refresh(None, {"mega-sena": [draw(1)]})
    assert "Fonte alternativa" in service.sync([mega_sena])
    assert [d.contest for d in service.history["mega-sena"]] == [1, 2, 3]
