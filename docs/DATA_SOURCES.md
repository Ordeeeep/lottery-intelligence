# Fontes de dados — Lottery Intelligence

Documento de referência sobre **de onde vêm os dados**, **como são validados** e **quais são as
limitações**. Verificado em **12/11/2026**.

> Os dados são públicos e pertencem à Caixa Econômica Federal. Este projeto não é afiliado à Caixa.
> A coleta é feita com intervalo mínimo entre requisições, `User-Agent` identificado e *backoff*
> exponencial — sem nunca martelar o serviço.

---

## 1. Política de fontes

1. **Oficial primeiro.** A fonte primária é a API pública de loterias da Caixa. Se ela responde, é
   ela que manda.
2. **Espelho só com justificativa.** Uma fonte alternativa só entra quando a oficial não cobre a
   modalidade, e isso fica registrado aqui, com atribuição.
3. **Origem sempre persistida.** Todo registro guarda `provider`, `source_url` e `collected_at`.
4. **Payload bruto arquivado.** Antes da normalização, a resposta é salva em `data/raw/`, o que torna
   a coleta auditável e reprocessável sem nova requisição.
5. **Nunca reescrever dados de forma silenciosa.** Divergência entre banco e fonte gera log de
   `WARNING` e registro em `ingestion_runs`.

---

## 2. Matriz de fontes

| Modalidade | `provider_slug` | Fonte primária | Status em 12/11/2026 | Concurso 1 |
| --- | --- | --- | --- | --- |
| Mega-Sena | `megasena` | API Caixa | ✅ disponível | 11/03/1996 |
| Lotofácil | `lotofacil` | API Caixa | ✅ disponível | 29/09/2003 |
| Quina | `quina` | API Caixa | ✅ disponível | 13/03/1994 |
| Lotomania | `lotomania` | API Caixa | ✅ disponível | 02/10/1999 |
| Dupla Sena | `duplasena` | API Caixa | ✅ disponível | 06/11/2001 |
| Timemania | `timemania` | API Caixa | ✅ disponível | 01/03/2008 |
| Dia de Sorte | `diadesorte` | API Caixa | ✅ disponível | 19/05/2018 |
| Super Sete | `supersete` | Espelho `loteriascaixa-api` (ver §4) | ⚠️ API oficial responde HTTP 500 | 2020 |

Volume histórico observado na verificação (último concurso de cada modalidade): **24.837 concursos**,
somando Mega-Sena 3.084, Lotofácil 3.827, Quina 7.165, Lotomania 2.998, Dupla Sena 3.031,
Timemania 2.466, Dia de Sorte 1.345 e Super Sete 921.

---

## 3. API oficial da Caixa

### Endpoints

```
GET https://servicebus2.caixa.gov.br/portaldeloterias/api/{provider_slug}
GET https://servicebus2.caixa.gov.br/portaldeloterias/api/{provider_slug}/{concurso}
```

- Sem o número do concurso, devolve o **último resultado publicado**.
- Com o número, devolve aquele concurso específico — inclusive o **concurso 1** de todas as
  modalidades verificadas, o que viabiliza o backfill completo.
- Resposta em JSON; não exige autenticação, mas exige `User-Agent` de navegador. Requisições sem
  cabeçalho adequado podem receber bloqueio.

### Campos relevantes

| Campo | Tipo | Uso no domínio |
| --- | --- | --- |
| `numero` | int | `Draw.contest` |
| `dataApuracao` | `dd/mm/yyyy` | `Draw.draw_date` |
| `listaDezenas` | `list[str]` | `Draw.numbers` (ordenado, zero-padded) |
| `dezenasSorteadasOrdemSorteio` | `list[str]` | ordem de sorteio (arquivada, não usada na análise) |
| `listaDezenasSegundoSorteio` | `list[str]` | `Draw.numbers` do 2º sorteio (Dupla Sena, `draw_index=1`) |
| `nomeTimeCoracaoMesSorte` | `str` | `Draw.extras["time_coracao"]` / `["mes_sorte"]` |
| `acumulado` | bool | metadado (relatórios futuros) |
| `valorEstimadoProximoConcurso` | float | metadado (relatórios futuros) |
| `numeroConcursoAnterior` / `numeroConcursoProximo` | int | navegação e detecção de lacunas |
| `listaRateioPremio[]` | list | faixas, ganhadores e prêmios (Etapa 5/7) |
| `localSorteio` / `nomeMunicipioUFSorteio` | str | proveniência do sorteio |

### Observações por modalidade

- **Dupla Sena** — `dezenasSorteadasOrdemSorteio` traz 12 dezenas (os dois sorteios concatenados).
  É preciso separar: `listaDezenas` (1º sorteio) + `listaDezenasSegundoSorteio` (2º). Ignorar essa
  distinção produz combinações inválidas de 12 dezenas.
- **Timemania** — sorteia 7 dezenas entre 1 e 80, e o apostador marca 10. `pick_size != draw_size`,
  e o modelo de domínio representa isso explicitamente.
- **Dia de Sorte** — 7 dezenas entre 1 e 31 (o universo tem o tamanho de um mês) + Mês da Sorte.
- **Super Sete** — 7 colunas independentes, um dígito 0–9 em cada. A ordem **importa**: `(1, 1, 9, 7,
  2, 6, 0)` é um resultado distinto de sua versão ordenada. Por isso `LotterySpec.numbers.order =
  column` e o armazenamento preserva a posição.
- **Lotomania** — universo 0–99 (o zero é dezena válida) e 0 acertos também premia.

---

## 4. Super Sete: por que um espelho

Em 12/11/2026, todas as tentativas contra o endpoint oficial de Super Sete retornaram **HTTP 500**
(inclusive o concurso 1), enquanto as demais sete modalidades responderam normalmente. O site oficial
publica o resultado, mas a API JSON não o expõe.

Solução adotada: espelho público `https://loteriascaixa-api.herokuapp.com/api/supersete/{concurso}`,
que devolve `dezenas` com os 7 dígitos posicionais.

Cuidados obrigatórios com essa fonte:

- a resposta é **latin-1** em campos textuais; decodificar antes de usar;
- campos vêm como *string* (`"concurso": 921` é int, mas dezenas são `"1"`, `"9"`, ...);
- é uma dependência de terceiro, então falha dela deve degradar a modalidade, **não** a execução
  inteira do pipeline;
- a origem fica registrada no banco (`provider = loteriascaixa-api`), nunca mascarada como Caixa.

**Status na Etapa 3:** o catálogo declara `provider: loteriascaixa-api` para Super Sete, então a
coleta usa o espelho automaticamente, enquanto as outras sete modalidades seguem na fonte oficial. A
troca de volta é uma linha do YAML (`provider: caixa`), assim que o endpoint oficial responder.

**Aberto:** investigar qual serviço o próprio site da Caixa usa para Super Sete. Se for estável,
promover a fonte oficial e rebaixar o espelho para fallback.

---

## 5. Estratégia de coleta

### Backfill

1. Ler o catálogo e, para cada modalidade, obter o último concurso da fonte.
2. Percorrer de 1 até o último, gravando cada payload em `data/raw/<lottery>/<contest>.json`.
3. Normalizar, validar contra o `LotterySpec` e fazer upsert em lote.
4. Reprocessáveis: se o payload existe em `data/raw/`, não há nova requisição.

Custo estimado do backfill completo: **~24.800 requisições** com intervalo mínimo de 1 s — cerca de
7 horas. Por isso o processo é retomável (estado por modalidade/último concurso) e roda em *job*
noturno, não no CI de pull request.

### Atualização incremental

1. `MAX(contest)` por modalidade no banco (hoje: no store NDJSON; a Etapa 4 troca a fonte da verdade).
2. Consultar o "*latest*" da fonte.
3. Se `latest > max(contest)`, coletar a janela `(max+1 ..= latest)`.
4. Tolerar lacunas: concursos ausentes na fonte não interrompem a janela; ficam registrados.
5. Se `latest < max(contest)`, **não** apagar nada: registrar divergência e seguir (a fonte pode
   republicar resultados).

`--limit N` processa no máximo N concursos da janela, o que permite testar a coleta em segundos.
`--force` refaz do concurso 1 ignorando o store **e** o arquivo de payload bruto.

### Cortesia com a fonte

| Parâmetro | Padrão | Configuração |
| --- | --- | --- |
| Intervalo mínimo entre requisições | 1,0 s | `LI_HTTP_MIN_INTERVAL` |
| Timeout | 20 s | `LI_HTTP_TIMEOUT` |
| Tentativas | 3 | `LI_HTTP_MAX_RETRIES` |
| Backoff exponencial | fator 1,5 | `LI_HTTP_BACKOFF` |
| Identificação | `User-Agent` do projeto | `LI_HTTP_USER_AGENT` |

Erros 4xx (exceto 429) não são repetidos; 429 e 5xx usam backoff com jitter.

---

## 6. Validação e deduplicação

Toda resposta passa pelas mesmas checagens antes de chegar ao banco:

1. **Estrutura** — campos obrigatórios presentes e com tipo esperado.
2. **Regras da modalidade** — quantidade de dezenas, faixa válida, unicidade (exceto Super Sete),
   `draw_index` dentro de `draws_per_contest`.
3. **Campos extras** — Time do Coração e Mês da Sorte são obrigatórios nas modalidades que os têm;
   qualquer campo extra é rejeitado.
4. **Data** — `dataApuracao` não pode estar no futuro (tolerância de 1 dia por fuso).
5. **Deduplicação** — chave natural `(lottery, contest, draw_index)`; o upsert ignora duplicatas e
   atualiza apenas metadados de coleta.
6. **Auditoria** — cada lote registra total lido, válido, inválido e ignorado, além do hash do
   payload.

Um registro inválido **não** derruba o lote: é registrado como erro com contexto e a execução
continua, para não perder 24 mil concursos por causa de um.

---

## 7. Limitações conhecidas

- **Sem previsão.** Nenhum dado aqui antecipa o próximo sorteio. Frequência, atraso e soma descrevem
  o passado.
- **Snapshot, não streaming.** O banco reflete a última coleta; use a rotina de atualização.
- **Concurso pode ser republicado.** Um resultado pode ser corrigido pela Caixa; a atualização
  sobrescreve os números e registra a divergência.
- **Lacunas de numeração.** Concursos especiais/cancelados podem gerar buracos; o código trata
  lacuna como ausência legítima, não como erro.
- **Espelho de terceiro (Super Sete).** Pode sair do ar; a modalidade degrada isoladamente.
- **Sem dados de apostas.** O projeto analisa resultados sorteados, não o volume apostado por
  combinação (isso permitiria analisar rateio, mas não previsão).

---

## 8. Atribuição

- Dados: Caixa Econômica Federal — <https://loterias.caixa.gov.br>.
- Espelho Super Sete: [`loteriascaixa-api`](https://loteriascaixa-api.herokuapp.com) (projeto de
  terceiros, sem vínculo).
- Este repositório não redistribui bases proprietárias; redistribui apenas resultados públicos já
  publicados pela Caixa.
