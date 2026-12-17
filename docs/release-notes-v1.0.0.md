# Lottery Intelligence v1.0.0

Primeira versão estável da plataforma de análise estatística das loterias brasileiras.

## O que você pode fazer com esta versão

- **Coletar** todo o histórico disponível das oito modalidades (Mega-Sena, Lotofácil, Quina,
  Lotomania, Dupla Sena, Timemania, Dia de Sorte e Super Sete), de forma retomável e idempotente.
- **Armazenar** em PostgreSQL (ou SQLite para desenvolvimento) com schema versionado por Alembic e
  auditoria de cada execução de coleta.
- **Analisar** frequência, atraso, par/ímpar, faixas, somas, sequências e repetições — sempre com o
  valor esperado ao lado e com a incerteza amostral explícita.
- **Gerar jogos** com sete estratégias, restrições próprias e semente reproduzível, comparando-as
  entre si com a referência aleatória incluída.
- **Explorar** tudo num dashboard Streamlit com seis páginas e links compartilháveis.
- **Experimentar** machine learning com validação temporal, teste de vazamento no CI e baseline
  obrigatório.

## Números da validação

| Item | Resultado |
| --- | --- |
| Testes automatizados | 340 (unitários, integração com PostgreSQL e AppTest do dashboard) |
| Modalidades no catálogo | 8, com regras e origem documentadas |
| Histórico verificado | ~24.800 concursos, do concurso 1 até o último publicado |
| Cobertura de código | alta em `src/` (ver `pytest --cov`) |
| Qualidade | `ruff`, `ruff format` e `mypy --strict` limpos |

## O que este projeto não faz

Sorteios são eventos aleatórios e independentes. **Nada aqui prevê o próximo resultado** e nenhuma
estratégia aumenta a probabilidade de ganhar. No backtest com 200 concursos reais de Mega-Sena, nem
"números quentes", nem "números frios", nem regressão logística ficaram acima do esperado — e o
projeto publica esse resultado em vez de escondê-lo.

## Como começar

```bash
git clone https://github.com/Ordeeeep/lottery-intelligence.git
cd lottery-intelligence

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev,dashboard,ml]"

lottery-intel db init
lottery-intel collect --lottery mega-sena --limit 200 --sink database
lottery-intel stats --lottery mega-sena
streamlit run app/dashboard/main.py
```

## Limitações conhecidas

- **Super Sete** usa um espelho comunitário: o endpoint oficial responde HTTP 500 (verificado em
  12/11/2026). A troca de volta é uma linha do YAML.
- **Coleta completa** das oito modalidades leva ~7 horas a 1 req/s; use `--limit` para amostras.
- **Dashboard sem autenticação**: não exponha a porta 8501 publicamente.
- **Testes de rede** (`pytest -m network`) são opt-in e dependem da disponibilidade da Caixa.

## Agradecimentos

A quem publica os resultados oficiais, a quem mantém o espelho usado por Super Sete e a quem
reportar problemas — principalmente os que envolvem honestidade estatística.

Licença MIT.
