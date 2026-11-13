#!/usr/bin/env sh
# Atualizacao incremental de todas as modalidades.
#
#   ./scripts/refresh.sh
#   ./scripts/refresh.sh --limit 200
#
# Requer LI_DATABASE_URL apontando para o banco de destino.
set -eu

: "${LI_DATABASE_URL:?defina LI_DATABASE_URL antes de rodar}"

echo "[1/3] aplicando migracoes"
lottery-intel db init

echo "[2/3] coleta incremental"
lottery-intel collect --all "$@"

echo "[3/3] resumo"
lottery-intel db stats
