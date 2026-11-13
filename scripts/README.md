# Scripts

Scripts operacionais usados pelos workflows do GitHub Actions e por quem prefere um comando único.
Todos assumem o pacote instalado (`pip install -e .`) e `LI_DATABASE_URL` configurado.

| Script | Função |
| --- | --- |
| `backfill.sh <slug>` | Carga histórica completa de uma modalidade (aplica migrações, coleta `--full`, mostra resumo) |
| `refresh.sh [args]` | Atualização incremental de todas as modalidades (repassa argumentos ao `collect`) |
| `export_draws.py` | Exporta o que está no banco para `data/processed/<slug>.ndjson` |
| `render_status.py` | Gera `docs/data-status.md` a partir dos snapshots do workflow |

Exemplos:

```bash
./scripts/backfill.sh mega-sena
./scripts/refresh.sh --limit 200
python scripts/export_draws.py --all
python scripts/render_status.py --input snapshots --output docs/data-status.md
```

Regras:

- todo script é idempotente e pode rodar duas vezes sem duplicar dados;
- todo script sai com código `0` (sucesso), `1` (erro de domínio) ou `2` (erro de uso);
- nada de segredo em argumento: configuração vem de variáveis `LI_*`.
