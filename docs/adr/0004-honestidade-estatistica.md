# ADR 0004 — Honestidade estatística como requisito de arquitetura

- **Status:** aceito
- **Data:** 2026-11-12
- **Contexto da etapa:** 1 (princípio) e etapas 5, 6, 7, 8 (implementação)

## Contexto

Análise de loteria é território fértil para falácias: "número atrasado tem que sair", "soma 150 é mais
provável", "a IA encontrou o padrão". Nenhuma dessas afirmações é verdadeira — sorteios são eventos
independentes e cada combinação válida tem a mesma probabilidade.

Um projeto open source sobre o tema tem duas opções: alimentar a fantasia (e ganhar engajamento) ou
entregar análise honesta (e educar). A escolha também é técnica: um sistema que promete previsão
mente na sua própria interface, o que é um defeito de produto.

## Decisão

A honestidade estatística entra como **requisito arquitetural verificável**, não como aviso em nota de
rodapé:

1. **Aviso obrigatório** no README, no dashboard (banner persistente) e em toda saída de geração de
   jogos.
2. **Baseline aleatório obrigatório**: toda comparação entre estratégias inclui a estratégia
   aleatória; todo experimento de ML inclui o baseline uniforme avaliado nos mesmos *splits*.
3. **Observado ao lado do esperado**: relatórios de frequência mostram o valor esperado e a
   incerteza amostral, para que desvios normais não sejam lidos como padrão.
4. **Sem vocabulário de previsão** na API pública: nada de `predict_next`, `best_numbers`,
   `guaranteed`. Nomes descrevem o passado (`frequency`, `gap`, `distribution`).
5. **Teste de guardrail** que falha se o aviso desaparecer do README ou do dashboard.
6. **Validação temporal obrigatória** em qualquer experimento de ML: features usam apenas dados
   anteriores ao alvo (`t`), com teste automatizado de vazamento.

## Consequências

**Positivas**

- O produto não pode "evoluir" para promessa de previsão sem quebrar testes e revisão.
- Contribuições com enquadramento enganoso são recusadas com base em critério objetivo.
- Diferencial real: poucos projetos do gênero são explícitos sobre isso.

**Negativas**

- Parte do público espera "os números que vão sair" e pode achar o projeto "sem graça".
- Custo recorrente: manter aviso, baselines e testes de vazamento em toda feature nova.
- Exige disciplina de linguagem em UI, docs e mensagens de commit.

## Alternativas consideradas

| Alternativa | Por que foi descartada |
| --- | --- |
| Só um aviso no README | Fácil de remover, invisível para quem usa o dashboard |
| Disclaimer jurídico genérico | Não impede a interface de sugerir previsão |
| Não abordar o tema | Enganoso por omissão: os gráficos seriam lidos como previsão |

## Referências

- `docs/ARCHITECTURE.md` §1 e §8
- `tests/test_structure.py::test_readme_states_the_randomness_disclaimer`
