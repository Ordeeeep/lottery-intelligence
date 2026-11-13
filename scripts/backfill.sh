#!/usr/bin/env sh
# Carga historica completa de uma modalidade.
#
#   ./scripts/backfill.sh mega-sena
#
# Requer LI_DATABASE_URL apontando para o banco de destino.
set -eu

lottery="${1:-}"
if [ -z "$lottery" ]; then
  echo "uso: $0 <slug>   (ex.: $0 mega-sena)" >&2
  exit 2
fi

: "${LI_DATABASE_URL:?defina LI_DATABASE_URL antes de rodar}"

echo "[1/3] aplicando migracoes"
lottery-intel db init

echo "[2/3] backfill de $lottery"
lottery-intel collect --lottery "$lottery" --full

echo "[3/3] resumo"
lottery-intel db stats
