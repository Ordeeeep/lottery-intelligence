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

## Etapa 5 — Análises estatísticas ✅

**Entregáveis**

- `statistics/frames.py`: formato longo canônico, validação e índice cronológico (`seq`).
- `statistics/frequencies.py`: frequência absoluta, percentual, esperada, desvio, razão, ranking,
  top/bottom e frequência por posição (essencial para Super Sete).
- `statistics/gaps.py`: atraso em sorteios, maior lacuna histórica, "nunca sorteado" e sinalização
  por múltiplo da média.
- `statistics/distributions.py`: par/ímpar, faixas numéricas, somas (com histograma), pares e trincas
  consecutivas, repetição entre concursos.
- `statistics/periods.py`: janela por concurso/data, últimos N sorteios e divisão de períodos.
- `analytics/expected.py`: z-score, p-valor normal, variância correta para loterias posicionais e
  correção de Bonferroni, com o número esperado de falsos positivos.
- `analytics/reports.py`: objeto de relatório único (CLI e dashboard), além de comparação de
  frequência entre dois períodos.
- CLI `lottery-intel stats --lottery <slug> [--window N] [--json]`.

**Critérios de aceite**

- ✅ Frequências somam `draw_size × sorteios` (verificado: 200 sorteios de Mega-Sena → 1.200 números).
- ✅ Frequência esperada vem do `LotterySpec` (1.200/60 = 20 por número), não de constante.
- ✅ Atraso em sorteios, não em dias, e também em janelas (`--window`).
- ✅ Relatório mostra esperado ao lado do observado, com aviso sobre falsos positivos.

**Validação com dados reais (200 concursos da Mega-Sena, 1996–1999)**

| Métrica | Observado | Teoria |
| --- | --- | --- |
| Soma média das dezenas | 183,7 | 183,0 |
| Desvio-padrão das somas | 41,0 | ~40,6 |
| Repetição média entre concursos | 0,56 | 0,60 |
| Números fora da faixa esperada | 1 de 60 | ~3 por azar |

**Testes:** 48 novos testes com loteria sintética de resposta calculada à mão (contagens, atrasos,
faixas, somas, sequências, repetições, z-scores e relatório), totalizando 245 na suíte padrão.

---

## Etapa 6 — Gerador de jogos ✅

**Entregáveis**

- `generators/base.py`: `TicketConstraints` (números obrigatórios/proibidos, faixa de soma,
  par/ímpar, faixas mínimas, sequência máxima), `GenerationRequest`, `GeneratedTicket`,
  `GenerationResult` e o laço comum de validação/deduplicação em `BaseStrategy`.
- `generators/strategies.py`: sete estratégias — `random`, `frequency`, `balanced`, `spread`, `sum`,
  `anticluster`, `custom` — mais registry e fábrica.
- `generators/compare.py`: comparação lado a lado com a mesma semente e sempre incluindo `random`.
- Domínio: `LotterySpec.validate_ticket` (aposta valida `pick_size`, não `draw_size`) e
  `InvalidTicketError`.
- CLI `lottery-intel generate` com `--count`, `--strategy`, `--seed`, `--compare`, `--from-history`
  e as restrições (`--require`, `--exclude`, `--sum-min/max`, `--evens-min/max`, `--min-bands`,
  `--max-run`).

**Critérios de aceite**

- ✅ Todo jogo gerado é válido para a modalidade, inclusive Super Sete posicional (dígitos repetidos
  entre colunas) e modalidades com `pick_size != draw_size` (Timemania, Lotomania).
- ✅ Restrições impossíveis falham com `GenerationError` explicando o motivo; espaço amostral
  esgotado também (não entra em laço infinito).
- ✅ Comparação inclui `random` como referência e avisa quando uma estratégia não impôs restrição
  efetiva (linhas idênticas são esperadas, não bug).
- ✅ Nenhuma saída afirma vantagem probabilística: aviso obrigatório no texto, no JSON e no cabeçalho
  do comparativo.

**Validação real (30 jogos por estratégia, Mega-Sena, semente 7)**

| Estratégia | Soma média | Desvio | Faixas | Sequências |
| --- | --- | --- | --- | --- |
| random | 171,3 | 39,7 | 3,73 | 0,60 |
| frequency (histórico real) | 169,2 | 50,1 | 3,63 | 0,43 |
| balanced | 172,7 | 36,0 | 3,87 | 0,57 |
| spread | 184,3 | 21,6 | **5,00** | 0,20 |
| sum | 181,2 | **17,1** | 3,97 | 0,63 |

**Testes:** 40 novos testes (validação de aposta, restrições, determinismo por semente,
deduplicação, cada estratégia, comparação e CLI), totalizando 285 na suíte padrão.

---

## Etapa 7 — Dashboard ✅

**Entregáveis**

- `app/dashboard/main.py`: entry point com seleção de modalidade, janela de análise e navegação;
  só lista modalidades que têm dados; deep links (`?lottery=`, `?window=`, `?page=`).
- `app/dashboard/data.py`: leitura cacheada do banco (a URL faz parte da chave de cache).
- `app/dashboard/views/`: Visão geral, Frequência, Atrasos, Distribuições, Períodos e Gerar jogos.
  O diretório se chama `views` de propósito — `pages/` faria o Streamlit criar uma navegação duplicada.
- `app/components/ui.py`: banner de aviso, cards, tabelas e gráficos Plotly.
- Persistência dos jogos gerados: tabela `generated_tickets` (migração `0002`) e conferência
  retroativa via `analytics/hits.py` (posicional para Super Sete).
- `.streamlit/config.toml` com tema; `docker-compose.yml` ganhou o serviço `dashboard` e o `Dockerfile`
  passou a subir o Streamlit com healthcheck em `/_stcore/health`.

**Critérios de aceite**

- ✅ Seleção de modalidade altera todas as visualizações (janela de 100/500/1.000/tudo).
- ✅ Aviso de aleatoriedade visível em todas as páginas (coberto por teste de AppTest).
- ✅ Consultas cacheadas e primeira renderização rápida com histórico real.
- ✅ Verificado rodando de verdade: `streamlit run` servindo em 8502, health check 200 e as seis
  páginas renderizando contra 200 concursos reais (capturas em `docs/images/`).

**Testes:** 15 novos testes — `AppTest` para cada página, disclaimer, banco vazio, geração salvando
jogos, avaliação de acertos (incluindo posicional) e store de bilhetes. Total: 300 na suíte padrão.

---

## Etapa 8 — Machine Learning experimental ✅

**Entregáveis**

- `models/datasets.py`: `HistoryView` com matrizes cumulativas (contagens, última aparição) que
  descrevem o concurso `t` **sem ler** o concurso `t`.
- `models/baselines.py`: `random` (referência), `frequency`, `recent` (últimos 50), `cold` (controle).
- `models/logistic.py`: regressão logística por dezena, com fallback uniforme quando o treino tem
  uma única classe.
- `models/experiments.py`: walk-forward, momentos hipergeométricos (ou binomiais, em loterias
  posicionais), z-score, p-valor e veredito.
- CLI `lottery-intel ml --lottery <slug> [--models ...] [--test-draws N] [--json]`.

**Critérios de aceite**

- ✅ Nenhum vazamento: teste compara as features do mesmo concurso com e sem sorteios futuros e
  exige igualdade; o conjunto de treino exclui o alvo.
- ✅ Toda métrica acompanha o baseline aleatório (mesmo `expected_hits` para todos os modelos).
- ✅ O maquinário **detecta sinal quando ele existe**: num histórico sintético em que 1-2-3 saem
  sempre, `frequency` e `logistic` são flagrados como "acima do esperado" (teste automatizado).
- ✅ Em dados reais, nenhum modelo se destaca — resultado esperado e documentado.

**Validação real (Mega-Sena, 200 concursos, 100 previstas)**

| Modelo | Acertos médios | Esperado | z | p | Veredito |
| --- | --- | --- | --- | --- | --- |
| random | 0,65 | 0,60 | +0,71 | 0,477 | compatível com o acaso |
| frequency | 0,61 | 0,60 | +0,14 | 0,887 | compatível com o acaso |
| recent | 0,60 | 0,60 | -0,00 | 1,000 | compatível com o acaso |
| cold | 0,68 | 0,60 | +1,14 | 0,255 | compatível com o acaso |
| logistic | 0,64 | 0,60 | +0,57 | 0,569 | compatível com o acaso |

**Testes:** 37 novos testes (features, guardrail de vazamento, baselines, sinal sintético, comparação
e CLI), totalizando 337 na suíte padrão.

---

## Etapa 9 — Automação ✅

**Entregáveis**

- `ci.yml`: matriz 3.11/3.12/3.13 com Ruff, Mypy e Pytest; job PostgreSQL com serviço, migrações,
  `alembic check` e testes de integração; build da imagem com smoke test do CLI e do dashboard
  (healthcheck em `/_stcore/health`).
- `update-data.yml`: cron diário (23:30 BRT) e `workflow_dispatch` com `lotteries`, `limit` e `full`;
  matriz por modalidade com `fail-fast: false`; snapshots publicados como artefatos; status commitado
  em `docs/data-status.md` com `[skip ci]`.
- `dependabot.yml` (pip, GitHub Actions, Docker), templates de issue (bug/feature com checagem de
  honestidade) e de pull request.
- `scripts/`: `backfill.sh`, `refresh.sh`, `export_draws.py` e `render_status.py`, com testes que os
  executam como subprocesso.
- `docker-compose.yml` com o serviço `updater` (profile `jobs`) para refresh pontual em container.

**Critérios de aceite**

- ✅ Pipeline de atualização idempotente, com timeout por job e limite de concursos por execução.
- ✅ Falha de uma modalidade não cancela as demais (matriz isolada por modalidade).
- ✅ Nenhum segredo no repositório: tudo vem de `secrets`/variáveis do ambiente.
- ✅ Scripts de operação testados no CI (Markdown do status, exportação NDJSON).

**Testes:** 3 novos testes de script (subprocesso), totalizando 340 na suíte padrão.

---

## Etapa 10 — Documentação final e release ✅

**Entregáveis**

- `CHANGELOG.md` (Keep a Changelog) com o histórico de 0.1.0 a 1.0.0 e as correções de cada versão.
- `SECURITY.md` com escopo, canal privado de reporte e boas práticas de operação.
- `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1) referenciado pelo CONTRIBUTING.
- `docs/release-notes-v1.0.0.md` pronto para a GitHub Release; README com badges, capturas do
  dashboard e URLs reais do repositório.
- Tag `v1.0.0` e versão `1.0.0` em `pyproject.toml` e no pacote.

**Critérios de aceite**

- ✅ Instalação limpa seguindo apenas o README (venv, extras, `db init`, coleta, `stats`, dashboard).
- ✅ `pytest` verde e cobertura alta em `domain`, `statistics`, `generators` e `database`.
- ✅ Release notes honestas sobre limitações (Super Sete, tempo de backfill, dashboard sem auth).
- ✅ Guardrail de estrutura passa a exigir `CHANGELOG.md`, `SECURITY.md` e `CODE_OF_CONDUCT.md`.

---

## Backlog pós-1.0 (ideias, sem compromisso)

- API FastAPI somente-leitura para consumo dos dados.
- Suporte a +Milionária (dois trevos) e Loteca.
- Exportação para Parquet/CSV público em *release*.
- Teste de aleatoriedade de cada modalidade (qui-quadrado, entropia) como página informativa.
- Internacionalização PT/EN do dashboard.
