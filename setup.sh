#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

USE_PULL=false
for arg in "$@"; do
  case "$arg" in
    --pull)
      USE_PULL=true
      ;;
    -h|--help)
      echo "Uso: ./setup.sh [--pull]"
      echo "  --pull   Usa imagens pré-compiladas do GHCR (docker-compose.ghcr.yml)"
      exit 0
      ;;
    *)
      echo "[ERRO] Opção desconhecida: $arg" >&2
      exit 1
      ;;
  esac
done

generate_secret() {
  local bytes="${1:-32}"
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex "$bytes"
  else
    python3 -c "import secrets; print(secrets.token_hex($bytes))"
  fi
}

echo "==> 1/5 Verificando arquivo .env..."
if [ ! -f ".env" ]; then
  POSTGRES_PWD="$(generate_secret 20)"
  REDIS_PWD="$(generate_secret 20)"
  JWT_SECRET="$(generate_secret 32)"

  cat > .env <<EOF
ENVIRONMENT=production
BASE_PATH=
NEXT_PUBLIC_BASE_PATH=
PUBLIC_APP_URL=https://localhost
HTTP_PORT=80
HTTPS_PORT=443
POSTGRES_DB=calcmateriais
POSTGRES_USER=calcmateriais
POSTGRES_PASSWORD=${POSTGRES_PWD}
REDIS_PASSWORD=${REDIS_PWD}
SECRET_KEY=${JWT_SECRET}
ACCESS_TOKEN_EXPIRE_MINUTES=480
COOKIE_SECURE=true
CORS_ORIGINS=https://localhost,http://localhost:3000
ALLOW_PUBLIC_REGISTRATION=false
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=noreply@calcmateriais.com
SMTP_USE_TLS=true
EOF
  chmod 600 .env
  echo "    .env gerado com segredos aleatórios."
else
  echo "    .env já existe — mantendo configuração atual."
fi

echo "==> 2/5 Verificando certificado TLS autoassinado..."
CERT_DIR="$ROOT_DIR/infra/nginx/certs"
mkdir -p "$CERT_DIR"
if [ ! -f "$CERT_DIR/server.crt" ] || [ ! -f "$CERT_DIR/server.key" ]; then
  openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
    -keyout "$CERT_DIR/server.key" \
    -out "$CERT_DIR/server.crt" \
    -subj "/CN=localhost/O=CalcMateriais/C=BR" \
    -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" >/dev/null 2>&1
  chmod 600 "$CERT_DIR/server.key"
  echo "    Certificado TLS autoassinado criado em infra/nginx/certs/."
else
  echo "    Certificado TLS já existe."
fi

COMPOSE_FILE="docker-compose.yml"
if [ "$USE_PULL" = true ]; then
  COMPOSE_FILE="docker-compose.ghcr.yml"
  echo "==> 3/5 Baixando imagens do GHCR e subindo stack..."
  docker compose -f "$COMPOSE_FILE" pull
  docker compose -f "$COMPOSE_FILE" up -d
else
  echo "==> 3/5 Construindo imagens locais e subindo stack..."
  docker compose -f "$COMPOSE_FILE" up -d --build
fi

echo "==> 4/5 Aguardando backend e executando migrations Alembic..."
for i in $(seq 1 30); do
  if docker compose -f "$COMPOSE_FILE" exec -T backend python -c "import app.main" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done
docker compose -f "$COMPOSE_FILE" exec -T backend alembic upgrade head

echo "==> 5/5 Criando administrador inicial (se ainda não existir)..."
docker compose -f "$COMPOSE_FILE" exec -T backend python -m app.cli seed-admin

echo ""
echo "CalcMateriais disponível em: https://localhost"
