"""Descriptive statistics over historical draws.

Planned modules (Etapa 5). Every function is a pure transformation of a
long-format frame ``(draw_id, lottery, contest, draw_date, position, number)``,
which keeps the code agnostic to the modality:

* ``frequencies.py`` -- absolute and relative frequency, ranking, expected
  frequency versus observed frequency.
* ``gaps.py`` -- time since last occurrence ("atraso"), gap distributions.
* ``distributions.py`` -- odd/even split, numeric bands, sums, pairs and
  triples, repeats between consecutive contests.
* ``periods.py`` -- slicing by historical window for period comparisons.

Pure functions, no database access: the caller passes a DataFrame, which makes
each statistic straightforward to unit test with hand-built fixtures.
"""

from __future__ import annotations

__all__: list[str] = []
