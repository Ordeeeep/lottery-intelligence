# Changelog

Todas as mudanças relevantes deste projeto são documentadas aqui.

O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto adere ao
[Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [1.0.0] - 2026-12-16

- Base com 15.078 concursos, inicializador SQLite e importação no Docker Compose.
- Opção para evitar repetição entre colunas do Super Sete.

Primeira versão estável. A plataforma cobre o ciclo completo: coleta oficial, armazenamento com
schema versionado, estatística descritiva honesta, geração de jogos, dashboard e área experimental de
machine learning com validação temporal.

### Adicionado

- Documentação final: `CHANGELOG.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, notas de release e
  capturas do dashboard no README.
- Badges de CI, licença e versão do Python; URLs do repositório ajustadas em todos os documentos.
- Página [docs/data-status.md](docs/data-status.md) com o estado dos dados por modalidade.

### Alterado

- README reescrito para refletir a entrega completa (status, comandos, automação, limitações).
- `docs/ROADMAP.md` marcado como concluído, com as evidências de validação de cada etapa.

## [0.8.0] - 2026-11-12

### Adicionado

- `ci.yml` com job PostgreSQL: migrações, `alembic check` (drift entre modelos e migrações), testes
  de integração e smoke do dashboard dentro da imagem Docker.
- `update-data.yml`: cron diário (23:30 America/Sao_Paulo), `workflow_dispatch` com `lotteries`,
  `limit` e `full`, matriz por modalidade com `fail-fast: false`, snapshots como artefatos e status
  commitado com `[skip ci]`.
- `scripts/backfill.sh`, `scripts/refresh.sh`, `scripts/export_draws.py` e
  `scripts/render_status.py`, todos cobertos por teste de subprocesso.
- Dependabot (pip, Actions e Docker), templates de issue (bug/feature) e de pull request.
- Serviço `updater` no `docker-compose.yml` (profile `jobs`).

### Corrigido

- `render_status.py` juntava as linhas da tabela Markdown com `""` em vez de `"\n"`.

## [0.7.0] - 2026-11-12

### Adicionado

- Área de ML experimental: `HistoryView` com features estritamente passadas, baselines
  (`random`, `frequency`, `recent`, `cold`), regressão logística por dezena e backtest walk-forward
  com comparação estatística contra a baseline hipergeométrica (binomial em loterias posicionais).
- CLI `lottery-intel ml` com `--models`, `--test-draws`, `--train-window`, `--refit-every` e `--json`.

### Corrigido

- `last_draw` marcava todas as dezenas no primeiro sorteio por comparar com o sentinela `-1`.

## [0.6.0] - 2026-11-12

### Adicionado

- Dashboard Streamlit com seis páginas (visão geral, frequência, atrasos, distribuições, períodos e
  gerador), banner de aviso em todas elas e deep links (`?lottery=`, `?window=`, `?page=`).
- Persistência dos jogos gerados (`generated_tickets`, migração `0002`) e conferência retroativa com
  contagem posicional para Super Sete.
- Serviço `dashboard` no `docker-compose.yml`; imagem com healthcheck em `/_stcore/health`.

### Corrigido

- Diretório `pages/` fazia o Streamlit criar uma navegação duplicada (renomeado para `views/`).
- `import app` falhava sob `streamlit run` (raiz do projeto agora entra no `sys.path`).
- `.streamlit/config.toml` continha docstring Python (TOML inválido) e era ignorado.
- `st.dataframe(height=None)` rejeitado pelo Streamlit 1.67.

## [0.5.0] - 2026-11-12

### Adicionado

- Gerador de jogos com sete estratégias (`random`, `frequency`, `balanced`, `spread`, `sum`,
  `anticluster`, `custom`), restrições do usuário, semente reproduzível, deduplicação e comparação
  lado a lado sempre incluindo a referência aleatória.
- `LotterySpec.validate_ticket` e `InvalidTicketError` para validar apostas (`pick_size`).

## [0.4.0] - 2026-11-12

### Adicionado

- Estatística descritiva pura: frequências, rankings, atrasos em sorteios, par/ímpar, faixas
  numéricas, somas, pares/trincas consecutivas, repetição entre concursos e janelas de período.
- `analytics`: observado × esperado com z-score, p-valor normal e correção de Bonferroni; relatório
  único compartilhado por CLI e dashboard; comparação de frequência entre períodos.
- CLI `lottery-intel stats`.

### Corrigido

- Rótulos de faixa numérica (`1-1`, `3-3`, …) por não atualizar o limite superior.

## [0.3.0] - 2026-11-12

### Adicionado

- Schema PostgreSQL/SQLite (`sources`, `draws`, `draw_numbers`, `draw_extras`, `ingestion_runs`),
  repositório com upsert idempotente e auditoria de execuções.
- Alembic com migração `0001`; `lottery-intel db init` e `alembic upgrade head` fazem o mesmo.
- CLI `db init` / `db stats` e `collect --sink database`.

### Corrigido

- `fileConfig` do Alembic desabilitava loggers já criados ao rodar migrações in-process.
- Metadado de licença no formato PEP 639 conflitava com o classifier, quebrando `pip install -e .`.

## [0.2.0] - 2026-11-12

### Adicionado

- Coleta histórica: cliente HTTP com retry, jitter, `Retry-After` e rate limit; normalização validada
  contra payloads reais das oito modalidades; coletores oficiais e espelho (Super Sete); arquivamento
  do payload bruto; serviço retomável (full/incremental/limit/force/dry-run).
- CLI `lottery-intel collect`.

### Corrigido

- Relatório de coleta exibia a janela inteira mesmo com `--limit`.

## [0.1.0] - 2026-11-12

### Adicionado

- Estrutura inicial: catálogo declarativo das oito modalidades validado por Pydantic, `LotterySpec` e
  `Draw`, configuração tipada, logging estruturado (console/JSON), hierarquia de exceções e CLI.
- Documentação de arquitetura, fontes de dados, roadmap e quatro ADRs.
- Dockerfile, docker-compose, `.env.example`, CI inicial e suíte de testes com guardrails.

[1.0.0]: https://github.com/Ordeeeep/lottery-intelligence/blob/main/docs/release-notes-v1.0.0.md
[0.8.0]: https://github.com/Ordeeeep/lottery-intelligence/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/Ordeeeep/lottery-intelligence/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/Ordeeeep/lottery-intelligence/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/Ordeeeep/lottery-intelligence/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/Ordeeeep/lottery-intelligence/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/Ordeeeep/lottery-intelligence/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/Ordeeeep/lottery-intelligence/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Ordeeeep/lottery-intelligence/releases/tag/v0.1.0
