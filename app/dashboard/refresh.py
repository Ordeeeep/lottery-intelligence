"""Incremental updates shared by concurrent visitors, with no Streamlit calls in workers."""

from __future__ import annotations

import logging
import os
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime
from threading import Lock

import pandas as pd
import streamlit as st

from app.dashboard.data import BR_TZ, clear_all_caches
from lottery_intelligence.collectors.base import build_collector
from lottery_intelligence.collectors.http import HttpClient
from lottery_intelligence.collectors.mirror import MirrorCollector
from lottery_intelligence.database.engine import Database
from lottery_intelligence.domain.draw import Draw
from lottery_intelligence.domain.spec import LotterySpec
from lottery_intelligence.exceptions import LotteryIntelligenceError
from lottery_intelligence.statistics.frames import draw_frame

log = logging.getLogger(__name__)


class Refresh:
    def __init__(self, url: str | None, history: dict[str, list[Draw]]) -> None:
        self.url = url
        self.history = history
        self.lock = Lock()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.job: Future[str] | None = None
        self.finished: datetime | None = None

    def start(self, specs: list[LotterySpec]) -> Future[str]:
        with self.lock:
            if self.job is None or self.job.done():
                self.job = self.pool.submit(self.sync, specs)
            return self.job

    def frame(self, slug: str) -> pd.DataFrame:
        with self.lock:
            draws = self.history[slug].copy()
        return draw_frame(draws)

    def sync(self, specs: list[LotterySpec]) -> str:
        db = Database.from_url(self.url) if self.url else None
        failures = []
        mirrors = []
        added = 0
        try:
            with HttpClient(timeout=5, max_retries=0, min_interval=1) as client:
                for spec in specs:
                    slug = spec.slug
                    try:
                        repo = db.repository() if db else None
                        previous = (
                            repo.list_draws(slug, limit=1) if repo else self.history[slug][-1:]
                        )
                        if not previous:
                            continue
                        last = previous[0]
                        collector = build_collector(spec, client=client)
                        can_fallback = slug in {"mega-sena", "lotofacil", "quina"}
                        try:
                            latest = collector.fetch_latest()
                            if not latest or latest[0].contest < last.contest:
                                raise ValueError("Stale source")
                        except (LotteryIntelligenceError, ValueError, TimeoutError):
                            if not can_fallback:
                                raise
                            collector = MirrorCollector(spec, client=client)
                            latest = collector.fetch_latest()
                            mirrors.append(spec.name)
                            can_fallback = False
                        end = latest[0].contest
                        if end < last.contest:
                            raise ValueError("Stale source")
                        for number in range(last.contest + 1, end + 1):
                            try:
                                batch = latest if number == end else collector.fetch_contest(number)
                            except (LotteryIntelligenceError, TimeoutError):
                                if not can_fallback:
                                    raise
                                collector = MirrorCollector(spec, client=client)
                                batch = collector.fetch_contest(number)
                                mirrors.append(spec.name)
                                can_fallback = False
                            if len(batch) != spec.draws_per_contest or {
                                d.draw_index for d in batch
                            } != set(range(spec.draws_per_contest)):
                                raise ValueError("Incomplete contest")
                            for draw in batch:
                                draw.validate_against(spec)
                                if draw.contest != number or draw.draw_date < last.draw_date:
                                    raise ValueError("Invalid sequence")
                            if repo:
                                repo.upsert(batch)
                            else:
                                with self.lock:
                                    self.history[slug].extend(batch)
                            added += 1
                            last = batch[0]
                    except Exception as error:
                        log.warning("Refresh failed for %s (%s)", slug, type(error).__name__)
                        failures.append(spec.name)
        finally:
            if db:
                db.dispose()
        self.finished = datetime.now(BR_TZ)
        message = f"{added} novo(s) concurso(s)" if added else "Sem novos concursos"
        if failures:
            message = (
                (f"{added} novo(s). " if added else "")
                + "Sem confirmação de "
                + ", ".join(failures)
            )
        if mirrors:
            message += " · Fonte alternativa para " + ", ".join(mirrors)
        return f"{message} · {self.finished:%d/%m %H:%M} (Brasília)"


@st.cache_resource(show_spinner=False)
def shared(url: str | None) -> Refresh:
    if url:
        return Refresh(url, {})
    from scripts.public_history import public_history

    return Refresh(None, public_history())


def render_refresh(service: Refresh, specs: list[LotterySpec]) -> None:
    if not specs or os.getenv("LI_AUTO_REFRESH", "1").lower() in {"0", "false", "off"}:
        return
    key = "_li_refresh"
    if key not in st.session_state:
        st.session_state[key] = service.start(specs)
    job = st.session_state[key]
    if isinstance(job, Future):
        if not job.done():
            with st.sidebar:
                _poll(job)
            return
        try:
            st.session_state[key] = job.result()
        except Exception:
            st.session_state[key] = "Não foi possível verificar os resultados. Histórico mantido."
        if service.url:
            clear_all_caches()
    st.sidebar.caption(st.session_state[key])
    if st.sidebar.button("Verificar resultados", icon=":material/refresh:", key="li_retry"):
        st.session_state[key] = service.start(specs)
        st.rerun()


@st.fragment(run_every=2)
def _poll(job: Future[str]) -> None:
    if job.done():
        st.rerun(scope="app")
    st.caption("Consultando novos concursos…")
