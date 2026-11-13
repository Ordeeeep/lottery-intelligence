# Status dos dados

> Arquivo gerado automaticamente pelo workflow `Update data` a partir dos snapshots de coleta.
> Não edite à mão.

Ainda não há execução registrada neste repositório. Para popular o banco e ver o status:

```bash
lottery-intel collect --all --sink database
lottery-intel db stats
```

Ou dispare o workflow **Update data** em Actions → Run workflow (aceita `lotteries`, `limit` e
`full` como parâmetros).

Depois da primeira execução, este arquivo passa a listar, por modalidade, quantos sorteios estão
armazenados e qual o intervalo de concursos/datas coberto.

Os dados descrevem o passado. Nenhuma modalidade listada aqui tem poder de prever o próximo sorteio;
ver [DATA_SOURCES.md](DATA_SOURCES.md) para origem e limitações.
