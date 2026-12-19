# syntax=docker/dockerfile:1
# =============================================================================
# Lottery Intelligence - imagem de runtime
#
#   docker build -t lottery-intelligence .
#   docker run --rm lottery-intelligence lotteries
#
# O dashboard Streamlit é o processo principal da imagem.
# =============================================================================

FROM python:3.15-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /build

RUN python -m venv /opt/venv

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN /opt/venv/bin/pip install --upgrade pip \
 && /opt/venv/bin/pip install ".[dashboard]"


FROM python:3.15-slim AS runtime

LABEL org.opencontainers.image.title="lottery-intelligence" \
      org.opencontainers.image.description="Analise estatistica de resultados historicos de loterias brasileiras" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    LI_ENVIRONMENT=production \
    LI_CONFIG_DIR=/app/config/lotteries \
    LI_DATA_DIR=/app/data \
    LI_LOG_FORMAT=json

RUN groupadd --system app \
 && useradd --system --gid app --create-home app

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app

COPY --chown=app:app config ./config
COPY --chown=app:app app ./app
COPY --chown=app:app scripts/seed.py ./scripts/seed.py
COPY --chown=app:app .streamlit ./.streamlit
COPY --chown=app:app migrations ./migrations
COPY --chown=app:app alembic.ini ./alembic.ini

RUN mkdir -p /app/data/raw /app/data/processed \
 && chown -R app:app /app/data

USER app

HEALTHCHECK --interval=30s --timeout=10s --start-period=25s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=5)" || exit 1

CMD ["streamlit", "run", "app/dashboard/main.py", "--server.port=8501", "--server.address=0.0.0.0"]
