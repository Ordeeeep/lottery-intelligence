# ADR 0002 — Catálogo declarativo de modalidades em YAML

- **Status:** aceito
- **Data:** 2026-11-12
- **Contexto da etapa:** 1 e 2

## Contexto

Oito modalidades, com regras que diferem em pontos sutis e importantes:

| Modalidade | Universo | Sorteia | Apostador marca | Extras | Sorteios/concurso |
| --- | --- | --- | --- | --- | --- |
| Mega-Sena | 1–60 | 6 | 6 | — | 1 |
| Lotofácil | 1–25 | 15 | 15 | — | 1 |
| Quina | 1–80 | 5 | 5 | — | 1 |
| Lotomania | 0–99 | 20 | 50 | — | 1 |
| Dupla Sena | 1–60 | 6 | 6 | — | 2 |
| Timemania | 1–80 | 7 | 10 | Time do Coração | 1 |
| Dia de Sorte | 1–31 | 7 | 7 | Mês da Sorte | 1 |
| Super Sete | 0–9 por coluna | 7 | 7 | — | 1 (posicional) |

Codificar isso com classes ou `if slug == ...` espalha conhecimento de domínio por todo o código e
transforma cada modalidade nova em uma mudança em vários arquivos — além de tornar fácil introduzir
uma regra inconsistente (por exemplo, aceitar o número 0 na Mega-Sena).

## Decisão

As regras de cada modalidade vivem em **`config/lotteries/<slug>.yaml`** e são carregadas em
`LotterySpec` (Pydantic v2, modelo imutável, `extra="forbid"`). O restante do sistema — validadores,
estatística, gerador, dashboard — **deriva** seu comportamento do `LotterySpec`, nunca do slug.

Regras de consistência são verificadas na carga, não em tempo de uso:

- `maximum > minimum`; `draw_size` e `pick_size` ≤ tamanho do universo;
- `order: column` exige `unique: false` e `draw_size == pick_size` (uma dezena por coluna);
- faixas de premiação únicas, decrescentes e ≤ `draw_size`;
- chaves de campos extras únicas;
- nome do arquivo igual ao `slug`.

Erro de catálogo é **fatal na inicialização** (`ConfigurationError`), com o arquivo e o motivo.

## Consequências

**Positivas**

- Adicionar modalidade = um YAML + um teste. Nenhuma linha de Python.
- Regras auditáveis por quem não programa (o arquivo é legível).
- Impossível ter duas fontes de verdade sobre a mesma regra.
- `LotterySpec` expõe derivados prontos: `outcome_space`, `ticket_space`,
  `probability_number_in_draw`, `canonicalize`, `validate_numbers`.

**Negativas**

- Modalidades com regra genuinamente diferente (ex.: +Milionária, com trevos) podem exigir novos
  campos no schema antes de entrar.
- O catálogo é lido no *startup*; em teste, é preciso limpar o cache (`registry.clear_cache()`).
- O YAML precisa ser distribuído junto da aplicação (Docker copia `config/`; `LI_CONFIG_DIR` cobre
  instalações atípicas).

## Alternativas consideradas

| Alternativa | Por que foi descartada |
| --- | --- |
| Subclasses de `Lottery` por modalidade | Duplica lógica e espalha regras por N arquivos |
| Tabela no banco | Regra de negócio viraria dado mutável em tempo de execução |
| Constantes em Python | Menos legível para não-programadores e mais difícil de validar |

## Referências

- `src/lottery_intelligence/domain/spec.py`
- `src/lottery_intelligence/domain/registry.py`
- `config/lotteries/`
