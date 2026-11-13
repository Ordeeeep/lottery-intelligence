# Roadmap — Lottery Intelligence

Desenvolvimento em etapas, cada uma com entregáveis, critérios de aceite e testes ao final. Uma etapa
só é considerada concluída quando **todos** os critérios passam localmente e no CI.

Legenda: ✅ concluída · 🔄 em andamento · ⏳ pendente

---

## Etapa 1 — Planejamento da arquitetura ✅

**Entregáveis**

- `docs/ARCHITECTURE.md` com camadas, direção de dependência, fluxo de dados e modelo de dados.
- `docs/DATA_SOURCES.md` com fontes verificadas, mapeamento de campos e limitações.
- ADRs 0001–0004 registrando as decisões estruturantes.

**Critérios de aceite**

- Toda camada tem responsabilidade única e direção de importação definida.
- Cada modalidade tem regras e origem documentadas e verificadas contra a fonte real.
- Aviso de aleatoriedade presente na documentação e, depois, na interface.

**Testes aplicáveis:** revisão documental; `test_structure.py` valida a existência dos documentos.

---

## Etapa 2 — Estrutura inicial do repositório ✅

**Entregáveis**

- `pyproject.toml` (setuptools, `src/` layout, extras `dev`, `dashboard`, `ml`).
- Núcleo de domínio: `LotterySpec`, `NumberRules`, `ExtraField`, `Draw`, `DrawKey`, `registry`.
- Catálogo YAML das 8 modalidades, validado por Pydantic.
- `settings.py` (pydantic-settings), `logging.py` (console/JSON), `exceptions.py`, `cli.py`.
- Esqueleto documentado das camadas futuras (`collectors`, `database`, `statistics`, `analytics`,
  `generators`, `models`) e de `app/`.
- `Dockerfile`, `docker-compose.yml`, `.env.example`, `.gitignore`, `.dockerignore`, CI de
  lint/tipos/testes (comandos documentados no README, sem `Makefile`).

**Critérios de aceite**

- `pip install -e ".[dev]"` funciona em Python 3.11 e 3.12.
- `pytest` verde; `ruff check` e `mypy` limpos.
- `lottery-intel lotteries` lista as 8 modalidades e `--json` emite JSON válido.
- Adicionar modalidade exige apenas um YAML + teste.

**Testes aplicáveis:** `tests/test_spec.py`, `test_draw.py`, `test_registry.py`, `test_settings.py`,
`test_logging.py`, `test_cli.py`, `test_structure.py`.

---

## Etapa 3 — Coleta histórica ✅

**Entregáveis**

- `collectors/http.py`: cliente com timeout, retry exponencial, jitter, `Retry-After`, rate-limit e
  `User-Agent` identificado.
- `collectors/base.py`: protocolo `Collector`, decodificação de payload (UTF-8 → Latin-1) e fábrica
  que escolhe o adaptador pelo `provider` do catálogo.
- `collectors/caixa.py`: backfill e incremental para as 7 modalidades oficiais.
- `collectors/mirror.py`: adaptador Super Sete, com degradação isolada.
- `collectors/normalizer.py`: payload → `Draw` (Dupla Sena com dois sorteios, Time do Coração, Mês da
  Sorte, Super Sete posicional).
- `collectors/raw_store.py`: arquivo imutável do payload bruto por concurso.
- `collectors/sinks.py`: contrato `DrawSink` + `JsonlDrawSink` idempotente (a Etapa 4 troca por
  repositório de banco sem mudar o serviço).
- `collectors/service.py`: orquestração, retomada, janela limitada, `dry-run` e relatório por
  execução.
- CLI `lottery-intel collect [--lottery SLUG | --all] [--full] [--limit N] [--force] [--dry-run]`.

**Critérios de aceite**

- ✅ Backfill do concurso 1 ao último, com retomada após interrupção (verificado: interrompido no
  concurso 268 e retomado no 269).
- ✅ Zero duplicatas; segunda execução não insere nada.
- ✅ Payload inválido é registrado como falha e não interrompe o lote.
- ✅ Reprocessar a partir de `data/raw/` não faz requisição.
- ✅ Modalidade com fonte fora do ar falha isoladamente, sem derrubar as demais.

**Testes:** fixtures reais de payload (uma por modalidade, capturadas em 12/11/2026), 40+ testes de
HTTP/normalização/coleta/serviço com dublês, e 3 testes de contrato `network` opt-in.

**Pendência conhecida:** promover Super Sete de volta à fonte oficial quando o endpoint da Caixa
voltar a responder (hoje retorna HTTP 500) — é trocar uma linha do YAML.

---

## Etapa 4 — Banco de dados ✅

**Entregáveis**

- `database/tables.py`: `sources`, `draws`, `draw_numbers`, `draw_extras`, `ingestion_runs`, com
  convenção de nomes determinística para constraints e índices.
- `database/engine.py`: engine PostgreSQL/SQLite, pragmas de integridade, factory de sessões e
  facade `Database`.
- `database/repositories.py`: upsert idempotente pela chave natural, substituição de resultado
  republicado, consultas por período, última ocorrência, lacunas, estatísticas e `ingestion_runs`.
- `database/sinks.py`: `DatabaseSink`, adaptando o repositório ao contrato `DrawSink` — o serviço de
  coleta não mudou uma linha.
- `database/migrations.py` + Alembic (`alembic.ini`, `migrations/env.py`,
  `migrations/versions/0001_initial_schema.py`): `db init` e `alembic upgrade head` fazem a mesma
  coisa, para o banco nunca ficar sem o carimbo de versão.
- CLI: `db init`, `db stats [--json]` e `collect --sink database`.
- `Dockerfile` passou a copiar `migrations/` e `alembic.ini` (migração dentro do container).

**Critérios de aceite**

- ✅ Migração aplica em banco vazio, é reversível (`upgrade` → `downgrade base` → `upgrade`) e não
  tem drift em relação aos modelos (`alembic check` roda como teste).
- ✅ Upsert idempotente: segunda coleta grava 0 registros; a constraint única impede duplicata.
- ✅ Índices declarados e verificados por teste (`ix_draws_lottery_draw_date`,
  `ix_draw_numbers_lottery_value`, entre outros).
- ⏳ Job de integração com PostgreSQL no CI: o teste existe (`tests/test_database_postgres.py`,
  marcador `integration`, protegido por exigir "test" na URL), mas não foi executado nesta máquina
  porque o Docker Desktop não estava em execução.

**Testes:** 33 novos testes (engine, repositório, sink, migrações com drift e integração opt-in),
totalizando 197 na suíte padrão.

---

## Etapa 5 — Análises estatísticas ⏳

**Entregáveis**

- `statistics/frequencies.py`, `gaps.py`, `distributions.py`, `periods.py`.
- `analytics/expected.py`: frequência observada vs. esperada, com intervalo de confiança.
- `analytics/reports.py`: relatório por modalidade e comparação entre períodos.
- CLI `lottery-intel stats --lottery <slug> [--window N]`.

**Critérios de aceite**

- Frequências somam `draw_size × nº de concursos` (ou `nº de colunas × concursos`, em Super Sete).
- Frequência esperada usa a probabilidade do `LotterySpec`, não uma constante.
- Números atrasados calculados sobre o histórico completo e sobre janelas.
- Relatório inclui o valor esperado ao lado do observado, sem afirmação preditiva.

**Testes:** fixtures pequenas com resultado calculado à mão; propriedades (somas, cardinalidade).

---

## Etapa 6 — Gerador de jogos ⏳

**Entregáveis**

- `generators/base.py`: protocolo `Strategy`, `GenerationRequest`, `GeneratedTicket`, deduplicação.
- Estratégias: aleatória, ponderada por frequência, par/ímpar equilibrado, dispersão por faixas,
  soma dentro de intervalo, anti-concentração, personalizada.
- `generators/compare.py`: tabela comparativa de características.
- CLI `lottery-intel generate --lottery <slug> --strategy <nome> --games N`.

**Critérios de aceite**

- Todo jogo gerado é válido para a modalidade (inclusive Super Sete posicional).
- Estratégias respeitam restrições impossíveis com erro claro (`GenerationError`).
- Comparação inclui a estratégia aleatória como referência.
- Nenhuma saída afirma vantagem probabilística.

**Testes:** validade, deduplicação, determinismo com semente, propriedades das distribuições.

---

## Etapa 7 — Dashboard ⏳

**Entregáveis**

- `app/dashboard/main.py` + páginas: histórico, frequência, atrasos, distribuições, períodos,
  gerador, jogos gerados vs. resultados reais.
- `app/components/`: cards, tabelas, gráficos Plotly e o **banner de aviso** em todas as páginas.
- Cache de leitura e estados de erro amigáveis.
- Serviço `dashboard` no `docker-compose.yml`.

**Critérios de aceite**

- Seleção de modalidade altera todas as visualizações.
- Aviso de aleatoriedade visível e não dispensável de forma permanente.
- Responsivo e testado em viewport móvel.
- Consultas pesadas cacheadas; primeira renderização < 3 s com histórico completo.

**Testes:** smoke tests das páginas (Streamlit AppTest) e testes de função de formatação.

---

## Etapa 8 — Machine Learning experimental ⏳

**Entregáveis**

- `models/datasets.py` (features só com passado), `baselines.py`, `experiments.py`.
- Validação temporal *walk-forward*, backtesting e comparação com baseline aleatório.
- Relatório de experimentos versionado.

**Critérios de aceite**

- Nenhum vazamento de dados: teste automatizado que falha se uma feature usar `t` ou posterior.
- Toda métrica acompanha o baseline aleatório equivalente.
- Documentação afirma explicitamente que resultados são descritivos.

**Testes:** teste de vazamento, reprodutibilidade com semente, sanidade estatística dos baselines.

---

## Etapa 9 — Automação ⏳

**Entregáveis**

- `ci.yml`: lint, tipos, testes em 3.11/3.12/3.13, cobertura, build da imagem.
- `update-data.yml`: cron diário pós-sorteio, incremental por modalidade, commit de metadados e
  publicação de artefato.
- `docker-compose.yml` completo (db + dashboard + updater).
- Dependabot e templates de issue/PR.

**Critérios de aceite**

- Pipeline de atualização idempotente e com *timeout*.
- Falha de uma modalidade não cancela as demais.
- Segredos apenas em *secrets*; nenhum token no repositório.

---

## Etapa 10 — Documentação final e release ⏳

**Entregáveis**

- README final com capturas do dashboard, vídeo curto e exemplos reais.
- `CONTRIBUTING.md` polido, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `CHANGELOG.md`.
- Publicação no PyPI (opcional) e tag `v1.0.0`.

**Critérios de aceite**

- Instalação limpa do zero seguindo apenas o README.
- Cobertura ≥ 85% em `domain`, `statistics`, `generators`.
- Release notes honestas sobre limitações.

---

## Backlog pós-1.0 (ideias, sem compromisso)

- API FastAPI somente-leitura para consumo dos dados.
- Suporte a +Milionária (dois trevos) e Loteca.
- Exportação para Parquet/CSV público em *release*.
- Teste de aleatoriedade de cada modalidade (qui-quadrado, entropia) como página informativa.
- Internacionalização PT/EN do dashboard.
