# ADR 0003 — Fonte oficial primeiro, espelho documentado como exceção

- **Status:** aceito
- **Data:** 2026-11-12
- **Contexto da etapa:** 1 (verificação) e 3 (implementação)

## Contexto

O projeto depende de uma fonte externa que não controla. A verificação feita em 12/11/2026 mostrou:

- a API pública da Caixa (`servicebus2.caixa.gov.br/portaldeloterias/api/...`) responde para
  **7 das 8** modalidades, inclusive o concurso 1 de cada uma (histórico completo desde 1994);
- **Super Sete retorna HTTP 500** em todos os concursos testados, embora o resultado exista no site;
- existem espelhos comunitários que cobrem todas as modalidades, com formatação inconsistente
  (latin-1, números como string, campos ausentes).

Um projeto de dados precisa de uma regra clara sobre precedência de fontes; sem ela, o banco acumula
dados de qualidade heterogênea sem que ninguém saiba de onde vieram.

## Decisão

1. **API oficial da Caixa é a fonte primária**, por modalidade, para as 7 que ela expõe.
2. **Super Sete usa espelho** (`loteriascaixa-api`) enquanto o endpoint oficial estiver quebrado,
   com `provider` gravado no banco e atribuição em `docs/DATA_SOURCES.md`. A falha do espelho
   degrada **apenas** Super Sete.
3. **Toda linha tem origem**: `provider`, `source_url`, `collected_at` e hash do payload.
4. **Payload bruto arquivado** em `data/raw/` antes da normalização; reprocessar não gera requisição.
5. A precedência de fontes é **configurável por modalidade** (campo do catálogo), não hardcoded.
6. A promoção de um espelho a fonte primária exige: verificação documentada, teste de contrato e
   atualização deste ADR.

## Consequências

**Positivas**

- Origem rastreável: dá para responder "de onde veio este número?" com um `SELECT`.
- Falha de terceiro não contamina as modalidades oficiais.
- Reprocessamento barato e auditoria possível (payload bruto imutável).

**Negativas**

- Duas implementações de coletor para manter, com formatos diferentes.
- Super Sete tem dependência de disponibilidade de terceiro (risco aceito e monitorado).
- `data/raw/` cresce (~24 mil arquivos JSON); mitigado por compressão e por ficar fora do Git.

## Alternativas consideradas

| Alternativa | Por que foi descartada |
| --- | --- |
| Só espelho comunitário | Perde a garantia de fonte primária e a atribuição oficial |
| Scraping do HTML do site da Caixa | Frágil, mais carga no servidor, parsing caro de manter |
| Só API oficial | Deixaria Super Sete de fora, contrariando o escopo do projeto |
| Base pronta de terceiro (CSV) | Sem garantia de atualidade nem de proveniência por registro |

## Referências

- `docs/DATA_SOURCES.md` §3 e §4
- `docs/ARCHITECTURE.md` §3
