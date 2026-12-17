# Lottery Intelligence

[![CI](https://github.com/Ordeeeep/lottery-intelligence/actions/workflows/ci.yml/badge.svg)](https://github.com/Ordeeeep/lottery-intelligence/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)

> Plataforma open source de análise estatística dos resultados históricos das loterias brasileiras.

**Lottery Intelligence** coleta todo o histórico disponível das loterias da Caixa, armazena em banco
de dados relacional, calcula estatísticas descritivas e permite explorar estratégias de composição
de jogos — tudo com código auditável, testes automatizados e documentação explícita sobre o que os
dados **não** podem dizer.

---

## ⚠️ Aviso importante (leia antes de qualquer coisa)

Sorteios de loteria são **eventos aleatórios independentes**. Cada combinação válida tem exatamente
a mesma probabilidade de ser sorteada, independentemente do que aconteceu antes.

- Frequências históricas **descrevem o passado**, não preveem o próximo sorteio.
- **Nenhuma** estratégia de geração de jogos aumenta a probabilidade matemática de ganhar em relação
  a qualquer outra combinação válida do mesmo tamanho.
- "Números atrasados" não estão "devendo" sair: a loteria não tem memória.
- O projeto existe para **organizar dados e estudar estatística**, não para vender método milagroso.

Modelos de Machine Learning neste repositório são tratados como **área experimental** e são sempre
comparados a um baseline aleatório equivalente.

---

## Status do projeto

| Etapa | Descrição | Status |
| :---: | --- | :---: |
| 1 | Planejamento da arquitetura | ✅ concluída |
| 2 | Estrutura inicial do repositório | ✅ concluída |
| 3 | Coleta histórica (backfill + atualização incremental) | ✅ concluída |
| 4 | Banco de dados (schema, repositórios, migrações) | ✅ concluída |
| 5 | Análises estatísticas | ✅ concluída |
| 6 | Gerador de jogos | ✅ concluída |
| 7 | Dashboard (Streamlit + Plotly) | ✅ concluída |
| 8 | Machine Learning experimental | ✅ concluída |
| 9 | Automação (GitHub Actions de testes e atualização de dados) | ✅ concluída |
| 10 | Documentação final e release `v1.0.0` | ⏳ próxima |

O que já funciona hoje:

- Catálogo declarativo das 8 modalidades, validado com Pydantic (`config/lotteries/*.yaml`).
- Objetos de domínio `LotterySpec` e `Draw` com validação de regras, datadas e sem I/O.
- **Coleta real** das 8 modalidades: cliente HTTP com retry exponencial, jitter, rate limiting e
  logging estruturado; normalização validada contra payloads reais de cada fonte.
- **Backfill retomável e atualização incremental** via CLI, com payload bruto arquivado por concurso
  e store idempotente (rodar duas vezes não duplica nada).
- **Banco de dados** (PostgreSQL em produção, SQLite em dev/CI) com schema versionado por Alembic,
  upsert idempotente, auditoria de execuções e consultas por período/lacuna.
- **Análises estatísticas**: frequência absoluta/relativa, ranking, atraso em sorteios, par/ímpar,
  faixas numéricas, somas, pares e trincas consecutivas, repetição entre concursos e comparação
  entre períodos.
- **Observado × esperado**: cada frequência vem acompanhada do valor teórico, do desvio e da
  correção de Bonferroni — desvios normais aparecem como normais.
- **Gerador de jogos** com 7 estratégias (aleatória, frequência, par/ímpar, faixas, soma,
  anti-concentração e personalizada), restrições do usuário, semente reproduzível e comparação lado
  a lado sempre incluindo a referência aleatória.
- **Dashboard** (Streamlit + Plotly) com seis páginas, deep links (`?lottery=...&page=...`), gráficos
  de frequência/atraso/distribuições, comparação de períodos e gerador com conferência retroativa.
- **ML experimental** com backtest *walk-forward*, features construídas só com o passado (teste de
  vazamento no CI), baselines obrigatórios e comparação estatística contra o jogo aleatório.
- Configuração tipada por ambiente (`.env`), logging estruturado (console/JSON) e exceções de domínio.
- CLI `lottery-intel` com `--version`, `lotteries`, `collect`, `db init`, `db stats`, `stats` e
  `generate`.
- Suíte de testes (unitários + guardrails de repositório + testes de rede opt-in), Ruff, Mypy
  `strict` e CI no GitHub Actions.

---

## Loterias suportadas

| Modalidade | Jogo do apostador | Dezenas sorteadas | Sorteios por concurso | Resultados possíveis | Apostas distintas |
| --- | --- | :---: | :---: | ---: | ---: |
| Mega-Sena | 6 de 60 | 6 | 1 | 50.063.860 | 50.063.860 |
| Lotofácil | 15 de 25 | 15 | 1 | 3.268.760 | 3.268.760 |
| Quina | 5 de 80 | 5 | 1 | 24.040.016 | 24.040.016 |
| Lotomania | 50 de 100 | 20 | 1 | 535.983.370.403.809.682.970 | 100.891.344.545.564.193.334.812.497.256 |
| Dupla Sena | 6 de 60 | 6 (×2) | 2 | 50.063.860 | 50.063.860 |
| Timemania | 10 de 80 | 7 + Time do Coração | 1 | 3.176.716.400 | 1.646.492.110.120 |
| Dia de Sorte | 7 de 31 | 7 + Mês da Sorte | 1 | 2.629.575 | 2.629.575 |
| Super Sete | 1 dígito por coluna (7 colunas) | 7 (0–9 por coluna) | 1 | 10.000.000 | 10.000.000 |

A arquitetura é orientada a dados: **adicionar uma modalidade é criar um arquivo YAML**, sem tocar
em código Python. Regras, faixas de premiação e campos extras vivem no catálogo.

---

## Arquitetura em um parágrafo

O código é dividido em camadas com direção única de dependência: `domain` (regras puras, sem I/O)
← `collectors` / `database` (infraestrutura) ← `statistics` / `analytics` / `generators`
(processamento) ← `app` (dashboard) e `cli`. Coleta nunca escreve no banco: devolve `Draw`
validado; persistência é responsabilidade da camada `database`. Detalhes, decisões e ADRs em
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

```
config/lotteries ──► domain.registry ──► domain.spec ◄── domain.draw
                                              │
        ┌─────────────────────────────────────┼──────────────────────────┐
        ▼                                     ▼                          ▼
   collectors ──► Draw                  statistics                  generators
        │                                     │                          │
        ▼                                     ▼                          ▼
    database (PostgreSQL) ◄──────────── analytics ◄──────────────── tickets
                                              │
                                              ▼
                                    app (Streamlit + Plotly)
```

## Stack

Python 3.11+ · Pandas · NumPy · Pydantic v2 · SQLAlchemy 2 · Alembic · PostgreSQL · Streamlit ·
Plotly · Scikit-learn (extra `ml`) · Pytest · Ruff · Mypy · Docker · GitHub Actions.

---

## Instalação

```bash
git clone https://github.com/Ordeeeep/lottery-intelligence.git
cd lottery-intelligence

python -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\Activate.ps1

pip install -e ".[dev,dashboard,ml]"   # biblioteca + dev + dashboard + ML
cp .env.example .env                   # ajuste o LI_DATABASE_URL se necessário
```

Para rodar apenas os testes, sem banco de dados:

```bash
pip install -e ".[dev]"
pytest
```

### Subindo o PostgreSQL com Docker

```bash
docker compose up -d db
```

O `docker-compose.yml` cria o banco `lottery` e o serviço do dashboard:

```bash
docker compose up -d --build   # db + dashboard em http://localhost:8501
```

O painel aplica as migrações antes de iniciar. Para carregar os primeiros 20 concursos,
execute o comando abaixo e clique em **Recarregar dados** no painel vazio.

```bash
docker compose exec dashboard lottery-intel collect --lottery mega-sena --limit 20 --sink database
```

Para continuar o histórico de todas as modalidades, use `docker compose --profile jobs run --rm updater`.
A conexão local usa a porta 5433. Entre os contêineres, o endereço é `db:5432`.

O workflow **Update data** requer o segredo `LI_DATABASE_URL` apontando para um banco
persistente acessível pelo GitHub Actions. Ele atualiza esse banco depois dos sorteios (ver
[Automação](#automação)).

---

## Uso

```bash
# Lista as modalidades do catálogo com regras e espaço amostral
lottery-intel lotteries

# Mesma informação em JSON (para scripts e pipelines)
lottery-intel lotteries --json

# Aponta para outro catálogo
lottery-intel --config-dir ./config/lotteries lotteries
```

### Coletar resultados

```bash
# Teste rápido: 5 concursos de uma modalidade, sem gravar nada
lottery-intel collect --lottery quina --limit 5 --dry-run

# Backfill histórico completo de uma modalidade (retomável)
lottery-intel collect --lottery mega-sena --full

# Atualização incremental de todas as modalidades (só o que falta)
lottery-intel collect --all

# Relatório em JSON
lottery-intel collect --lottery mega-sena --limit 2 --json
```

Como funciona:

- **Incremental (padrão)**: consulta o último concurso publicado e coleta apenas a partir do próximo
  concurso ausente do store. Interromper e rodar de novo retoma de onde parou.
- **`--full`**: começa do concurso 1. **`--force`**: refaz do concurso 1 ignorando o que já existe.
- **`--limit N`**: processa no máximo N concursos — útil para testar sem baixar 3.000.
- Cada payload bruto é salvo em `data/raw/<provider>/<lottery>/<contest>.json` **antes** de ser
  interpretado; processar de novo esse concurso não faz nova requisição.
- Os jogos normalizados vão para `data/processed/<lottery>.ndjson`, com upsert idempotente por
  `(lottery, contest, draw_index)`.

Custo aproximado do backfill completo das 8 modalidades: **~24.800 requisições** a 1 req/s (cerca de
7 horas). Para uma modalidade só, Mega-Sena são ~3.100 concursos (~50 minutos).

### Banco de dados

Por padrão a coleta grava em NDJSON (`--sink files`). Para usar o banco:

```bash
# 1. suba o PostgreSQL (ou use SQLite para testar rápido)
docker compose up -d db
# alternativa local, sem Docker:
#   export LI_DATABASE_URL=sqlite+pysqlite:///./data/lottery.db

# 2. aplique as migrações
lottery-intel db init

# 3. colete direto no banco
lottery-intel collect --lottery mega-sena --sink database

# 4. veja o que está armazenado
lottery-intel db stats
lottery-intel db stats --json
```

- `db init` executa `alembic upgrade head` (idempotente); o mesmo comando serve para produção:
  `LI_DATABASE_URL=... alembic upgrade head`.
- A chave natural `(lottery, contest, draw_index)` é única no banco: recoletar não duplica.
- Se a fonte republicar um resultado, os números são substituídos e a divergência vai para o log.
- Cada execução de coleta grava uma linha em `ingestion_runs` (auditoria).

### Análises estatísticas

```bash
# relatório completo de uma modalidade
lottery-intel stats --lottery mega-sena

# apenas os últimos 100 sorteios
lottery-intel stats --lottery mega-sena --window 100

# para scripts e gráficos
lottery-intel stats --lottery mega-sena --json
```

O relatório traz frequência (mais e menos sorteados), atraso em sorteios, distribuição par/ímpar,
faixas numéricas, somas, pares e trincas consecutivas, repetição entre concursos e a comparação entre
observado e esperado — sempre com o valor teórico ao lado e com o número de falsos positivos que o
azar produziria.

`stats` lê do banco, então rode antes `collect --sink database` (ou use `LI_DATABASE_URL` apontando
para um SQLite local).

### Gerar jogos

```bash
# 5 jogos aleatórios (a referência honesta)
lottery-intel generate --lottery mega-sena -n 5

# ponderado pela frequência histórica (precisa de dados no banco)
lottery-intel generate --lottery mega-sena --strategy frequency --from-history -n 5

# restrições do usuário: incluir 5 e 10, evitar 1 e 2, soma entre 150 e 210
lottery-intel generate --lottery mega-sena -n 3 --require 5,10 --exclude 1,2 \
  --sum-min 150 --sum-max 210

# comparar todas as estratégias (mesma semente, mesma quantidade de jogos)
lottery-intel generate --lottery mega-sena --compare -n 30

# saída para scripts
lottery-intel generate --lottery mega-sena -n 3 --json
```

Estratégias disponíveis: `random`, `frequency`, `balanced`, `spread`, `sum`, `anticluster`, `custom`
(`--strategy` + `--help` mostra a descrição). Toda saída carrega o aviso de que nenhuma estratégia
altera a probabilidade de ganhar — e a comparação inclui sempre a aleatória como referência.

### Dashboard

```bash
streamlit run app/dashboard/main.py
# abre em http://localhost:8501
```

Seis páginas, todas com o aviso de aleatoriedade no topo:

| Página | O que mostra |
| --- | --- |
| **Visão geral** | período, métricas do recorte, últimos 10 concursos e leitura rápida |
| **Frequência** | gráfico observado × esperado, rankings e tabela com desvio, z-score e p |
| **Atrasos** | atraso de cada dezena em sorteios, último concurso e maior lacuna histórica |
| **Distribuições** | par/ímpar, faixas, somas, pares/trincas consecutivas e repetições |
| **Períodos** | comparação de frequência antes × depois de um concurso de corte |
| **Gerar jogos** | gera, salva e confere os jogos contra o histórico carregado |

![Visão geral do dashboard](docs/images/dashboard-overview.png)

![Frequência das dezenas](docs/images/dashboard-frequency.png)

As visualizações são **compartilháveis por link**: `?lottery=mega-sena&window=500%20últimos&page=Frequência`.

O dashboard lê do banco (`LI_DATABASE_URL`); sem dados ele mostra o comando exato para popular.
Para subir tudo em containers: `docker compose up -d --build` (dashboard em `localhost:8501`).

### Publicar o dashboard

O procedimento para publicar o dashboard no Streamlit Community Cloud está em
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). A publicação exige um PostgreSQL externo: o filesystem
do Streamlit Cloud pode ser reiniciado e não deve ser usado para armazenar o banco.

Em Python:

```python
from datetime import date

from lottery_intelligence import Draw, get_spec

spec = get_spec("mega-sena")
draw = Draw(
    lottery="mega-sena",
    contest=3084,
    draw_date=date(2026, 11, 10),
    numbers=(6, 14, 22, 30, 31, 37),
)
draw.validate_against(spec)

print(spec.format_numbers(draw.numbers))  # 06 - 14 - 22 - 30 - 31 - 37
print(f"{spec.outcome_space:,}")  # 50,063,860
```

### Machine Learning experimental

```bash
# backtest walk-forward dos cinco modelos (random, frequency, recent, cold, logistic)
lottery-intel ml --lottery mega-sena --test-draws 100

# só os modelos que você quer, com saída para script
lottery-intel ml --lottery mega-sena --models random,frequency --json
```

Cada previsão usa **apenas** os sorteios anteriores ao concurso previsto; um teste automatizado
falha se uma feature enxergar o futuro. A saída compara a média de acertos com a média teórica de um
jogo aleatório (hipergeométrica, ou binomial em loterias posicionais) e mostra z, p e veredito:

```
MODEL      TESTES  ACERTOS  ESPERADO      Z      P  PREMIADOS  VEREDITO
random     100     0.65     0.60         +0.71  0.477  0  compatível com o acaso
frequency  100     0.61     0.60         +0.14  0.887  0  compatível com o acaso
recent     100     0.60     0.60         -0.00  1.000  0  compatível com o acaso
cold       100     0.68     0.60         +1.14  0.255  0  compatível com o acaso
logistic   100     0.64     0.60         +0.57  0.569  0  compatível com o acaso
```

Nos 200 concursos reais de Mega-Sena usados na validação, **nenhum modelo ficou acima do acaso** —
nem a regressão logística, nem "números quentes", nem "números frios". Esse é o resultado esperado
numa loteria justa, e é o que o projeto publica.

### Variáveis de ambiente

Todas as configurações usam o prefixo `LI_`. Veja [.env.example](.env.example). As principais:

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `LI_DATABASE_URL` | `postgresql+psycopg://lottery:lottery@localhost:5433/lottery` | Conexão (aceita `sqlite` para desenvolvimento) |
| `LI_CONFIG_DIR` | `./config/lotteries` | Catálogo de modalidades |
| `LI_DATA_DIR` | `./data` | Dados brutos e processados |
| `LI_LOG_LEVEL` | `INFO` | Nível de log |
| `LI_LOG_FORMAT` | `console` | `console` ou `json` |
| `LI_HTTP_MIN_INTERVAL` | `1.0` | Intervalo mínimo entre requisições (segundos) |

---

## Estrutura do repositório

```
lottery-intelligence/
├── app/                      # Streamlit (dashboard)
│   ├── dashboard/            # main, data (cache) e views/ (uma por página)
│   └── components/           # banner de aviso, cards e gráficos Plotly
├── config/lotteries/         # catálogo declarativo das modalidades (YAML)
├── data/                     # raw/ e processed/ (fora do controle de versão)
├── docs/                     # arquitetura, fontes de dados, roadmap, ADRs
├── migrations/               # migrações Alembic (schema versionado)
├── scripts/                  # utilitários operacionais (backfill, export)
├── src/lottery_intelligence/
│   ├── domain/               # spec, draw, registry  (sem I/O)
│   ├── collectors/           # coleta, normalização e orquestração
│   ├── database/             # engine, schema, migrações, repositórios
│   ├── statistics/           # estatística descritiva (funções puras)
│   ├── analytics/            # relatórios, observado × esperado, comparação de períodos
│   ├── generators/           # estratégias de geração e comparativo
│   ├── models/               # ML experimental: features, baselines e backtest
│   ├── cli.py                # CLI `lottery-intel`
│   ├── settings.py           # configuração tipada
│   ├── logging.py            # logs estruturados
│   └── exceptions.py         # hierarquia de erros
├── tests/                    # pytest (unitário + integração + AppTest)
├── docs/images/              # capturas do dashboard usadas no README
├── .github/                  # workflows, dependabot, templates
├── .streamlit/config.toml    # tema do dashboard
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── requirements.txt
├── CHANGELOG.md
├── SECURITY.md
├── CODE_OF_CONDUCT.md
└── .env.example
```

---

## Automação

| Workflow | Quando roda | O que faz |
| --- | --- | --- |
| `CI` | push em `main` e PRs | Ruff, Mypy, Pytest em 3.11/3.12/3.13, PostgreSQL com migrações + `alembic check` + testes de integração, e build da imagem com smoke test do dashboard |
| `Update data` | diariamente às 23:30 (America/Sao_Paulo) e sob demanda | Coleta incremental por modalidade (matrix, `fail-fast: false`), publica snapshots e atualiza [docs/data-status.md](docs/data-status.md) |

`Update data` aceita `lotteries`, `limit` e `full` como entrada manual — o padrão é incremental com
limite de 500 concursos por modalidade, para caber no tempo do runner. Uma modalidade que falha não
cancela as outras.

Manutenção automatizada: Dependabot semanal (pip e Actions) e mensal (Docker), templates de issue e
de pull request que já exigem a checagem de honestidade estatística.

## Qualidade

```bash
pytest --cov=lottery_intelligence --cov-report=term-missing
ruff check .
ruff format --check .
mypy
```

Situação atual: **340 testes** (unitários + integração + AppTest do dashboard), cobertura alta em
`src/`, `ruff` e `mypy --strict` limpos.

O CI roda tudo isso em Python 3.11, 3.12 e 3.13 a cada push e pull request, valida as migrações
contra um PostgreSQL real e constrói a imagem Docker com smoke test do dashboard.

---

## Dados e fontes

Os dados vêm da **API oficial de loterias da Caixa Econômica Federal**
(`servicebus2.caixa.gov.br/portaldeloterias/api/...`), que expõe todos os concursos desde o início
de cada modalidade. Super Sete é a exceção: o endpoint oficial não responde, então ela usa uma fonte
espelho documentada, com atribuição.

Formato de resposta, mapeamento de campos, estratégia de backfill, limites de cortesia e limitações
conhecidas estão em [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).

> Este projeto **não** é afiliado à Caixa Econômica Federal. Os dados são públicos; a coleta respeita
> limites de requisição e identifica-se por `User-Agent`.

---

## Roadmap

Todas as etapas planejadas foram entregues na `v1.0.0`. O histórico detalhado, com critérios de
aceite e evidências de validação, está em [docs/ROADMAP.md](docs/ROADMAP.md); as mudanças por versão
estão em [CHANGELOG.md](CHANGELOG.md).

Ideias para depois da 1.0 (sem compromisso): API somente-leitura, +Milionária e Loteca, exportação
Parquet pública e um teste formal de aleatoriedade por modalidade.

---

## Contribuindo

Contribuições são bem-vindas: correções, novas modalidades, análises, testes e melhorias de UI.
Leia [CONTRIBUTING.md](CONTRIBUTING.md) antes de abrir um PR. Em especial:

- novas modalidades entram como YAML em `config/lotteries/`, com teste;
- toda análise precisa deixar claro que descreve o passado;
- nada de promessa de previsão ou "método infalível" — PRs com esse enquadramento são recusados.

---

## Licença

[MIT](LICENSE). Use, estude, modifique e compartilhe.

---

<details>
<summary>English summary</summary>

**Lottery Intelligence** is an open-source Python platform for the statistical analysis of Brazilian
lottery history (Mega-Sena, Lotofácil, Quina, Lotomania, Dupla Sena, Timemania, Dia de Sorte and
Super Sete). It collects official Caixa results, stores them in PostgreSQL, computes descriptive
statistics and generates number combinations under configurable strategies.

Lottery draws are independent random events: historical frequencies describe the past and do **not**
predict future draws. No strategy implemented here improves the odds of winning compared to any
other valid combination of the same size. The project is built for data exploration and statistical
education, and it enforces that framing in its docs, UI and tests.

Architecture: a pure `domain` layer (declarative YAML catalog validated by Pydantic), infrastructure
layers (`collectors`, `database`), processing layers (`statistics`, `analytics`, `generators`), and
an `app` presentation layer. Stack: Python 3.11+, Pandas, NumPy, Pydantic, SQLAlchemy, PostgreSQL,
Streamlit, Plotly, Scikit-learn, Pytest, Docker, GitHub Actions. Licensed under MIT.

</details>
