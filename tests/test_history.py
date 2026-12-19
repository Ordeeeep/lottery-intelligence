from pathlib import Path

from scripts.seed import TOTALS, load_history


def test_bundled_history():
    history = load_history()
    for slug, count in TOTALS.items():
        assert [draw.contest for draw in history[slug]] == list(range(1, count + 1))
    assert history["mega-sena"][0].numbers == (4, 5, 30, 33, 41, 52)
    assert history["super-sete"][-1].numbers == (6, 8, 1, 0, 1, 9, 8)


def test_public_sessions_are_isolated(monkeypatch):
    monkeypatch.setenv("LI_AUTO_REFRESH", "0")
    from streamlit.testing.v1 import AppTest

    def open_generator():
        app = AppTest.from_file(
            str(Path(__file__).resolve().parents[1] / "streamlit_app.py"), default_timeout=30
        )
        app.query_params["lottery"] = "mega-sena"
        app.query_params["page"] = "Gerar jogos"
        app.run()
        assert not app.exception
        return app

    first = open_generator()
    next(b for b in first.button if b.label == "Gerar jogos").click().run()
    assert not first.exception
    assert len(first.session_state["_tickets_mega-sena"]) == 5
    second = open_generator()
    assert "_tickets_mega-sena" not in second.session_state
    assert len(second.sidebar.selectbox[0].options) == 4
