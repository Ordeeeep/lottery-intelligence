from scripts.seed import TOTALS, load_history


def test_bundled_history():
    history = load_history()
    for slug, count in TOTALS.items():
        assert [draw.contest for draw in history[slug]] == list(range(1, count + 1))
    assert history["mega-sena"][0].numbers == (4, 5, 30, 33, 41, 52)
    assert history["super-sete"][-1].numbers == (6, 8, 1, 0, 1, 9, 8)
