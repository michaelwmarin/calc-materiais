#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

EMAIL="admin@calcmateriais.com"
PASSWORD=""
COMPOSE_FILE="docker-compose.yml"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --email)
      EMAIL="$2"
      shift 2
      ;;
    --password)
      PASSWORD="$2"
      shift 2
      ;;
    --ghcr)
      COMPOSE_FILE="docker-compose.ghcr.yml"
      shift
      ;;
    -h|--help)
      echo "Uso: ./scripts/reset_password.sh [--email admin@calcmateriais.com] [--password NOVA_SENHA] [--ghcr]"
      echo "Se --password for omitido, uma senha forte de 16 caracteres será gerada automaticamente."
      exit 0
      ;;
    *)
      echo "[ERRO] Argumento desconhecido: $1" >&2
      exit 1
      ;;
  esac
done

if [ -n "$PASSWORD" ]; then
  docker compose -f "$COMPOSE_FILE" exec -T backend python -m app.cli reset-password --email "$EMAIL" --password "$PASSWORD"
else
  docker compose -f "$COMPOSE_FILE" exec -T backend python -m app.cli reset-password --email "$EMAIL"
fi
