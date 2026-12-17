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

## Primeira execução

O [guia de instalação](../README.md) inclui as opções SQLite e Docker Compose.
A base de 16/12/2026 contém 15.078 concursos em quatro modalidades. Os demais
históricos exigem coleta pela rede. O Super Sete usa uma fonte alternativa e
preserva a ordem das colunas. O painel não oferece autenticação própria.

Sorteios são aleatórios. A análise histórica não prevê resultados futuros.
