# Arquitetura — Lottery Intelligence

Este documento explica **como** o projeto é organizado e **por quê**. Ele é a referência para
contribuições: se uma mudança contraria uma regra daqui, ela precisa vir acompanhada de um ADR
(`docs/adr/`) que justifique a exceção.

---

## 1. Objetivos e não-objetivos

### Objetivos

1. **Fonte de verdade única** para os resultados históricos das loterias brasileiras, com origem
   registrada, validação e idempotência.
2. **Catálogo declarativo**: regras de cada modalidade em YAML, validadas por Pydantic, sem código
   específico por loteria.
3. **Análises reproduzíveis**: toda estatística é uma função pura sobre um DataFrame, testável com
   fixtures pequenas.
4. **Comparação honesta**: qualquer "estratégia" é sempre confrontada com o espaço amostral uniforme
   e com um baseline aleatório.
5. **Operável**: CLI para jobs, dashboard para exploração, Docker para execução, CI para garantia de
   qualidade.

### Não-objetivos

- Prever o resultado do próximo sorteio (impossível, por definição do problema).
- Recomendar "o melhor jogo" — não existe jogo com probabilidade maior.
- Vender, sugerir ou ranquear métodos como vantagem estatística.
- Substituir os canais oficiais da Caixa (o projeto é um espelho analítico, não uma fonte primária).

---

## 2. Camadas e direção de dependência

```
┌──────────────────────────────────────────────────────────────┐
│  app/ (Streamlit)          cli.py                             │  apresentação
├──────────────────────────────────────────────────────────────┤
│  analytics        generators         models (ML)             │  orquestração
├──────────────────────────────────────────────────────────────┤
│  statistics (pandas puro)                                    │  processamento
├──────────────────────────────────────────────────────────────┤
│  collectors (HTTP)        database (SQLAlchemy)              │  infraestrutura
├──────────────────────────────────────────────────────────────┤
│  domain: spec · draw · registry        + settings · logging   │  núcleo
└──────────────────────────────────────────────────────────────┘
```

| Camada | Pode importar | Nunca importa | Teste |
| --- | --- | --- | --- |
| `domain` | stdlib, Pydantic, PyYAML | pandas, SQLAlchemy, requests, Streamlit | unitário, sem I/O |
| `collectors` | `domain`, `exceptions`, `logging`, `settings`, requests | `database`, `app` | unitário com HTTP mockado + `network` |
| `database` | `domain`, `exceptions`, `settings`, SQLAlchemy | `collectors`, `app` | integração (SQLite/PostgreSQL) |
| `statistics` | pandas, numpy, `domain` | `database`, `app`, `requests` | unitário com fixtures |
| `analytics` | `statistics`, `domain`, repositórios abstratos | `app` | unitário + integração |
| `generators` | `domain`, `statistics` (leitura) | `database`, `app` | unitário (propriedades estatísticas) |
| `models` (ML) | `statistics`, `domain`, scikit-learn | `app` | unitário + backtesting |
| `app`, `cli` | tudo | — | smoke tests |

**Regra dura:** `domain` é livre de I/O. É o que permite validar regras de negócio em milissegundos e
reutilizar o núcleo em qualquer contexto (CLI, API futura, notebook).

**Regra dura:** `collectors` devolvem `Draw` validados e **nunca** escrevem no banco. Persistência é
um passo separado, idempotente e testável de forma independente.

---

## 3. Fluxo de dados

### Backfill (carga histórica)

```
catálogo YAML ──► Collector (HTTP, retry, rate-limit) ──► payload bruto (data/raw)
                                   │
                                   ▼
                          Normalizer (campo → Draw)
                                   │
                                   ▼
                        Draw.validate_against(spec)
                                   │
                                   ▼
                     DrawRepository.upsert(draws)  ──► PostgreSQL
```

- O payload bruto é arquivado **antes** da normalização
  (`data/raw/<provider>/<lottery>/<contest>.json`), o que permite reprocessar sem bater na fonte
  novamente.
- A normalização é determinística: mesma entrada ⇒ mesmo `Draw`.
- O upsert usa a chave natural `(lottery, contest, draw_index)`, então repetir uma carga não duplica
  registros nem altera dados já corretos (apenas atualiza `collected_at` e a origem).

### Atualização incremental

1. Descobre o último concurso **no banco** por modalidade (`MAX(contest)`).
2. Consulta o endpoint "*latest*" da fonte e compara com o banco.
3. Coleta apenas a janela faltante, tolerando buracos (concursos cancelados ou fora de ordem).
4. Registra a execução em `ingestion_runs` (início, fim, quantidade, erros) para auditoria.

### Análise

```
banco ──► repositório ──► DataFrame longo (draw_id, lottery, contest, draw_date, position, number)
                                   │
                                   ▼
                        statistics (funções puras) ──► tabelas/gráficos ──► app
```

O **formato longo** é a decisão central: uma linha por número sorteado. Ele resolve de uma vez as
análises de loterias posicionais (Super Sete, onde a coluna importa) e as não-posicionais, sem dois
caminhos de código. Consultas "por dezena" viram group-by; consultas "por concurso" viram pivot.

---

## 4. Modelo de dados

### Catálogo (arquivos, versionado)

`config/lotteries/<slug>.yaml` → `LotterySpec`:

- `numbers`: `minimum`, `maximum`, `draw_size`, `pick_size`, `unique`, `order`
  (`ascending` | `column`), `digits`;
- `draws_per_contest` (Dupla Sena = 2);
- `prize_tiers` (faixas pagas, em ordem decrescente);
- `extras` (Time do Coração, Mês da Sorte);
- `provider` / `provider_slug` / `official_url` — rastreabilidade da origem.

`pick_size > draw_size` é permitido: Timemania (marca 10, sorteia 7) e Lotomania (marca 50, sorteia
20) existem, e o modelo precisa representar isso corretamente para calcular probabilidades.

### Banco (Etapa 4)

| Tabela | Papel |
| --- | --- |
| `draws` | um registro por `(lottery, contest, draw_index)`: data, origem, hash do payload |
| `draw_numbers` | um registro por número sorteado, com `position` e `value`; `lottery` desnormalizado para evitar join nas consultas de frequência |
| `draw_extras` | campos extras (`time_coracao`, `mes_sorte`) |
| `sources` | procedência normalizada (`name`, `kind` = official/mirror) |
| `ingestion_runs` | auditoria de cada execução: janela, contadores, status, versão |
| `generated_tickets` | jogos gerados (números em JSON) para conferência retroativa no dashboard |

Índice único em `(lottery, contest, draw_index)` — é o que garante idempotência. Índice em
`(lottery, value)` em `draw_numbers` — é o que sustenta as análises de frequência. Um índice em
`(lottery, draw_date)` cobre consultas por período.

O schema é versionado com Alembic (`migrations/versions/`), e um teste roda `alembic check` para
falhar quando um modelo muda sem migração correspondente. `lottery-intel db init` executa
`alembic upgrade head`, de modo que o banco criado pela CLI já nasce com `alembic_version` correto.

---

## 5. Decisões arquiteturais

| ADR | Decisão |
| --- | --- |
| [0001](adr/0001-layout-e-camadas.md) | Layout `src/` + separação em camadas com dependência unidirecional |
| [0002](adr/0002-catalogo-declarativo.md) | Regras das modalidades em YAML validado por Pydantic |
| [0003](adr/0003-fontes-de-dados.md) | API oficial da Caixa como fonte primária; espelho documentado só onde a oficial falha |
| [0004](adr/0004-honestidade-estatistica.md) | Baseline aleatório e aviso obrigatório como requisito de arquitetura |

---

## 6. Extensibilidade

### Adicionar uma modalidade

1. Criar `config/lotteries/<slug>.yaml` com as regras e faixas de premiação.
2. Adicionar a origem em `docs/DATA_SOURCES.md`.
3. Adicionar um teste que carregue o catálogo e valide um draw real dessa modalidade.

Nenhuma alteração em `statistics`, `generators` ou `app` é necessária: tudo deriva do `LotterySpec`.

### Adicionar uma fonte de dados

Implementar o protocolo de coletor (Etapa 3), declarar `provider` e `provider_slug` no catálogo e
registrar a precedência em `docs/DATA_SOURCES.md`. A normalização continua sendo responsabilidade do
coletor; o domínio não muda.

### Adicionar uma estratégia de geração

Implementar o protocolo `Strategy` (Etapa 6): recebe `LotterySpec` + `GenerationRequest` e devolve
`GeneratedTicket`s válidos e deduplicados. Toda estratégia é obrigada a expor suas características
(média de soma, distribuição par/ímpar, dispersão por faixa) para permitir comparação — e a
comparação inclui sempre a estratégia aleatória.

---

## 7. Tratamento de erros e observabilidade

- Toda exceção de domínio herda de `LotteryIntelligenceError` e carrega `context` (dict), que vai
  para o log estruturado. Um erro de parsing registra arquivo, concurso e motivo — não "algo deu
  errado".
- A CLI converte exceções de domínio em **exit code 1** com log, sem traceback sujo para o usuário;
  tracebacks ficam disponíveis via `LI_LOG_LEVEL=DEBUG`.
- Logs em JSON (uma linha por evento) com `timestamp`, `level`, `logger`, `service`, `message` e
  `context`. Em desenvolvimento, formato de console legível.
- Coleta registra métricas por execução: concursos novos, atualizados, ignorados e falhos.

---

## 8. Estratégia de testes

| Nível | O que cobre | Marcador |
| --- | --- | --- |
| Unitário | `domain`, `statistics`, `generators`, `logging`, `settings`, CLI | — |
| Integração | repositórios contra SQLite e, no CI, PostgreSQL | `integration` |
| Rede | contrato das fontes reais (poucas requisições, cacheadas) | `network` |
| Guardrail de repositório | arquivos obrigatórios, aviso de aleatoriedade, diretórios de dados limpos | — |

Testes de rede são **opt-in**: `pytest -m network`. O CI padrão não depende da disponibilidade da
Caixa, o que mantém o pipeline estável.

---

## 9. Convenções

- Python 3.11+; tipagem completa (`mypy --strict` em `src/`).
- Docstrings e identificadores em inglês; documentação de usuário e mensagens de interface em
  português.
- Funções de análise são **puras** (entram dados, saem dados) e recebem `LotterySpec` quando o
  comportamento depende das regras.
- Nada de `print` em código de biblioteca: use `get_logger(...)`.
- `<slug>` sempre em kebab-case e igual ao nome do arquivo YAML.
