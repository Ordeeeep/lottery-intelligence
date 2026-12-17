# Contribuindo com o Lottery Intelligence

Obrigado pelo interesse. Este documento explica como preparar o ambiente, o que esperamos de um
pull request e quais critérios são inegociáveis.

---

## Antes de tudo: enquadramento

Loteria é sorteio aleatório. Contribuições que apresentem o projeto como ferramenta de previsão,
"método infalível", "números que vão sair" ou vantagem probabilística **serão recusadas**,
independentemente da qualidade do código. Isso não é preferência de estilo: é uma decisão de
arquitetura registrada no [ADR 0004](docs/adr/0004-honestidade-estatistica.md) e coberta por teste.

---

## Ambiente de desenvolvimento

Requisitos: Python 3.11+ e Git. Docker é opcional (apenas para PostgreSQL).

```bash
git clone https://github.com/Ordeeeep/lottery-intelligence.git
cd lottery-intelligence

python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1

pip install -e ".[dev,dashboard]"
pre-commit install
cp .env.example .env
```

Verifique se está tudo certo:

```bash
pytest
ruff check .
ruff format --check .
mypy
```

### Banco de dados

Testes padrão usam SQLite. Para rodar os testes de integração com PostgreSQL:

```bash
docker compose up -d db
LI_DATABASE_URL=postgresql+psycopg://lottery:lottery@localhost:5432/lottery pytest -m integration
```

---

## Fluxo de trabalho

1. Abra uma issue descrevendo o problema ou a proposta (use os templates).
2. Crie um branch a partir de `main`: `feat/minha-feature`, `fix/meu-bug`, `docs/meu-texto`.
3. Faça commits pequenos e com mensagem no padrão **Conventional Commits**
   (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`).
4. Garanta que `pytest`, `ruff` e `mypy` passam localmente.
5. Abra o PR preenchendo o template, ligando à issue e descrevendo o comportamento antes/depois.

O CI precisa ficar verde. PRs que reduzem cobertura de `domain`, `statistics` ou `generators` sem
justificativa são devolvidos.

---

## Padrões de código

- **Tipagem completa** em `src/` (`mypy --strict`). Nada de `Any` onde um tipo real existe.
- **Docstrings** em todas as funções públicas; identificadores em inglês, documentação de usuário em
  português.
- **Sem `print`** em código de biblioteca — use `get_logger(__name__)`.
- **Funções de análise puras**: recebem DataFrame/`LotterySpec`, devolvem DataFrame/estruturas.
- **Erros de domínio** derivam de `LotteryIntelligenceError`, com `context` útil para log.
- Respeite a direção de dependência das camadas (`docs/ARCHITECTURE.md` §2): `domain` não importa
  pandas, SQLAlchemy, requests nem Streamlit.

---

## Adicionando uma modalidade

1. Crie `config/lotteries/<slug>.yaml` (o nome do arquivo deve ser igual ao `slug`).
2. Documente a origem em `docs/DATA_SOURCES.md` (endpoint, campos, particularidades).
3. Adicione um teste em `tests/` validando um resultado real dessa modalidade.
4. Rode `lottery-intel lotteries` e confirme que ela aparece com as regras corretas.

Não é necessário alterar código Python — se você precisou, provavelmente a regra não é declarativa o
suficiente e vale discutir na issue primeiro.

## Adicionando uma análise

1. Implemente em `statistics/` como função pura, ou em `analytics/` se precisar de banco/repositório.
2. Escreva o teste com uma fixture pequena e resultado calculado à mão.
3. Se a análise for exibida no dashboard, inclua o valor esperado ao lado do observado.
4. Nada de linguagem preditiva: descreva o passado.

## Adicionando uma fonte de dados

Discuta antes em uma issue: precedência de fontes é uma decisão registrada
([ADR 0003](docs/adr/0003-fontes-de-dados.md)). Toda fonte nova precisa de `provider`, atribuição,
tratamento de falha isolada e teste de contrato.

---

## Testes

| Marcador | Quando usar |
| --- | --- |
| (sem marcador) | Testes unitários rápidos, sem rede e sem banco |
| `@pytest.mark.integration` | Precisa de banco |
| `@pytest.mark.network` | Faz requisição real; não roda no CI padrão |

```bash
pytest                      # suíte padrão
pytest -m integration       # integração
pytest -m network           # contrato das fontes reais
pytest --cov=lottery_intelligence --cov-report=term-missing
```

---

## Decisões de arquitetura

Mudanças estruturais (nova camada, nova dependência pesada, mudança de schema, mudança de fonte
primária) exigem um ADR em `docs/adr/`, numerado sequencialmente e referenciado em
`docs/ARCHITECTURE.md` §5. Use o formato dos ADRs existentes: contexto, decisão, consequências e
alternativas descartadas.

---

## Código de conduta

Este projeto adota o [Código de Conduta](CODE_OF_CONDUCT.md) do Contributor Covenant. Seja
respeitoso e objetivo: crítica é bem-vinda, desqualificação pessoal não.

## Segurança

Vulnerabilidades devem ser reportadas em canal privado, conforme [SECURITY.md](SECURITY.md) — não
abra issue pública com detalhes técnicos.

---

## Dúvidas

Abra uma issue com a label `question` ou participe das discussões. Não envie e-mail privado para
pedir suporte — perguntas públicas ajudam outras pessoas.
