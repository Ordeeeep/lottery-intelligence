# Scripts

Scripts operacionais de linha de comando. São atalhos para operações que também existem na CLI
`lottery-intel` — servirão para *jobs* (CI, cron, containers) onde um comando único é mais prático.

| Script | Etapa | Função |
| --- | --- | --- |
| `backfill.sh` | 3 | Carga histórica completa de uma modalidade (retomável) |
| `refresh.sh` | 3 | Atualização incremental das 8 modalidades |
| `export_parquet.sh` | 5 | Exporta o histórico para `data/processed/*.parquet` |
| `check_sources.sh` | 9 | Testa a disponibilidade das fontes e falha se alguma estiver fora |

Enquanto os scripts não existem, use a CLI:

```bash
lottery-intel lotteries            # catálogo carregado e validado
lottery-intel lotteries --json     # mesma informação em JSON
```

Regras:

- todo script é idempotente e pode rodar duas vezes sem duplicar dados;
- todo script sai com código `0` (sucesso), `1` (erro de domínio) ou `2` (erro de uso);
- nada de segredo em argumento: configuração vem de variáveis `LI_*`.
