#!/usr/bin/env bash
# Verificações do projeto, as mesmas do GitHub Actions. Requer apenas Docker.
# Não usa o .env nem os containers em execução, e não altera as imagens "latest" locais.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

FAST=false
for arg in "$@"; do
  case "$arg" in
    --fast)
      FAST=true
      ;;
    -h|--help)
      echo "Uso: ./scripts/check.sh [--fast]"
      echo "  --fast   Não monta as imagens finais do backend e do frontend"
      exit 0
      ;;
    *)
      echo "[ERRO] Opção desconhecida: $arg" >&2
      exit 1
      ;;
  esac
done

echo "==> 1/3 Backend: ruff e pytest..."
docker build --target test -t calc-materiais-backend:test ./backend
docker run --rm --network none -v "$ROOT_DIR/backend:/app:ro" calc-materiais-backend:test ruff check --no-cache .
docker run --rm --network none -v "$ROOT_DIR/backend:/app:ro" calc-materiais-backend:test

echo "==> 2/3 Frontend: build, TypeScript e ESLint..."
docker build --target builder -t calc-materiais-frontend:check ./frontend
docker run --rm --network none calc-materiais-frontend:check sh -c 'npm run typecheck && npm run lint'

if [ "$FAST" = true ]; then
  echo "==> 3/3 Imagens finais: ignoradas (--fast)."
else
  echo "==> 3/3 Imagens finais..."
  docker build -t calc-materiais-backend:check ./backend
  docker build -t calc-materiais-frontend:check ./frontend
fi

echo "OK: todas as verificações passaram."
