#!/usr/bin/env bash
# Testes de interface (Playwright), no local e no GitHub Actions. Requer apenas Docker.
# Sobe PostgreSQL, Redis, backend e frontend descartáveis, sob /materiais, e remove tudo ao terminar.
#
# Isolamento: todos os contêineres dividem uma rede sem nenhuma interface além da própria máquina (--network none).
# Não há porta publicada nem caminho até outros contêineres, e o .env e o docker-compose.yml não são lidos.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

case "${1:-}" in
  -h|--help)
    echo "Uso: ./scripts/check-e2e.sh [argumentos do Playwright]"
    echo "  Ex.: ./scripts/check-e2e.sh tests/admin.spec.ts --project=desktop"
    echo "  E2E_WORKERS   Testes em paralelo (padrão: 3)"
    echo "  Em caso de falha, capturas, traces e logs ficam em e2e/test-results/"
    exit 0
    ;;
esac

RUN="cm-e2e-$$-$RANDOM"
RESULTS="$ROOT_DIR/e2e/test-results"
STARTED=$SECONDS

cleanup() {
  local rc=$?
  trap - EXIT INT TERM
  # Só os contêineres desta execução, pelo rótulo exclusivo
  local ids
  ids=$(docker ps -aq --filter "label=calc-materiais.e2e=$RUN")
  # shellcheck disable=SC2086
  [ -z "$ids" ] || docker rm -fv $ids >/dev/null || rc=1
  if [ -n "$(docker ps -aq --filter "label=calc-materiais.e2e=$RUN")" ]; then
    echo "[ERRO] Sobraram contêineres com o rótulo calc-materiais.e2e=$RUN." >&2
    rc=1
  fi
  [ "$rc" -ne 0 ] || rm -rf "$RESULTS"
  echo "==> Ambiente temporário removido ($((SECONDS - STARTED)) s)."
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "==> 1/4 Imagens..."
# As imagens finais, como em produção, com nomes próprios: as "latest" locais não mudam
# As três ao mesmo tempo; o erro de cada uma aparece na saída
PIDS=()
docker build -q -t calc-materiais-backend:e2e ./backend >/dev/null &
PIDS+=($!)
docker build -q -t calc-materiais-frontend:e2e --build-arg NEXT_PUBLIC_BASE_PATH=/materiais ./frontend >/dev/null &
PIDS+=($!)
docker build -q -t calc-materiais-e2e:latest ./e2e >/dev/null &
PIDS+=($!)
for pid in "${PIDS[@]}"; do wait "$pid"; done

echo "==> 2/4 Ambiente temporário..."
# Segredos desta execução. Passados pelo nome, não aparecem na lista de processos
POSTGRES_PASSWORD=$(openssl rand -hex 16)
SECRET_KEY=$(openssl rand -hex 32)
E2E_PASSWORD=$(openssl rand -hex 16)
E2E_TOTP_SECRET=$(openssl rand 20 | base32)
DATABASE_URL="postgresql+psycopg2://e2e:${POSTGRES_PASSWORD}@127.0.0.1:5432/calcmateriais_e2e"
REDIS_URL="redis://127.0.0.1:6379/0"
export POSTGRES_PASSWORD SECRET_KEY E2E_PASSWORD E2E_TOTP_SECRET DATABASE_URL REDIS_URL

# start <nome> <rede> [opções do docker run]
start() {
  local name=$1 network=$2
  shift 2
  docker run -d --name "$RUN-$name" --label "calc-materiais.e2e=$RUN" --network "$network" "$@" >/dev/null
}

wait_for() {
  local what=$1
  shift
  for _ in $(seq 120); do
    if "$@" >/dev/null 2>&1; then return 0; fi
    sleep 0.5
  done
  echo "[ERRO] $what não respondeu em 60 s." >&2
  return 1
}

NET="container:$RUN-postgres"
start postgres none --tmpfs /var/lib/postgresql/data \
  -e POSTGRES_USER=e2e -e POSTGRES_DB=calcmateriais_e2e -e POSTGRES_PASSWORD postgres:16-alpine
start redis "$NET" --tmpfs /data redis:7-alpine redis-server --bind 127.0.0.1 --save ""

BACKEND=(-e ENVIRONMENT=production -e BASE_PATH=/materiais -e PUBLIC_APP_URL=http://localhost:8081
  -e COOKIE_SECURE=false -e DATABASE_URL -e REDIS_URL -e SECRET_KEY calc-materiais-backend:e2e
  uvicorn app.main:app --host 127.0.0.1 --proxy-headers "--forwarded-allow-ips=*")
start api "$NET" "${BACKEND[@]}" --port 8000
start api-publica "$NET" -e PUBLIC_CALCULATOR_ENABLED=true "${BACKEND[@]}" --port 8001
start web "$NET" -e HOSTNAME=127.0.0.1 calc-materiais-frontend:e2e
start proxy "$NET" -v "$ROOT_DIR/e2e/nginx.conf:/etc/nginx/nginx.conf:ro" nginx:1.27-alpine

# Pelo TCP: durante a preparação do banco, o PostgreSQL só atende pelo socket
wait_for PostgreSQL docker exec "$RUN-postgres" pg_isready -q -h 127.0.0.1 -U e2e -d calcmateriais_e2e
for name in api:8081/materiais/api api-publica:8082/materiais/api web:8081/materiais; do
  wait_for "${name%%:*}" docker exec "$RUN-proxy" wget -q -O /dev/null "http://127.0.0.1:${name#*:}/health"
done

# Confere o isolamento antes de gravar qualquer dado: nenhuma rota de rede e só endereços locais
while read -r name network; do
  case "$network" in
    none|container:*) ;;
    *) echo "[ERRO] $name está na rede '$network'." >&2; exit 1 ;;
  esac
done < <(docker ps -a --filter "label=calc-materiais.e2e=$RUN" --format '{{.Names}}' |
  xargs docker inspect -f '{{.Name}} {{.HostConfig.NetworkMode}}')
if [ "$(docker exec "$RUN-postgres" sh -c 'tail -n +2 /proc/net/route | wc -l')" -ne 0 ]; then
  echo "[ERRO] O ambiente temporário tem saída para a rede." >&2
  exit 1
fi

docker exec -i -e E2E_PASSWORD -e E2E_TOTP_SECRET "$RUN-api" python - < e2e/seed.py

echo "==> 3/4 Playwright..."
rm -rf "$RESULTS"
mkdir -p "$RESULTS"
RC=0
docker run --rm --init --name "$RUN-playwright" --label "calc-materiais.e2e=$RUN" --network "$NET" \
  --user "$(id -u):$(id -g)" --cpus 2 --shm-size 512m -e HOME=/tmp -e CI -e E2E_WORKERS -e E2E_PASSWORD \
  -e E2E_TOTP_SECRET \
  -v "$ROOT_DIR/e2e/playwright.config.ts:/e2e/playwright.config.ts:ro" \
  -v "$ROOT_DIR/e2e/support:/e2e/support:ro" -v "$ROOT_DIR/e2e/tests:/e2e/tests:ro" \
  -v "$RESULTS:/e2e/test-results" \
  calc-materiais-e2e:latest npx playwright test "$@" || RC=$?

echo "==> 4/4 Logs do servidor..."
# Os erros 500 dos testes são simulados no navegador: nenhum pode ter vindo do servidor
for name in api api-publica web; do
  docker logs "$RUN-$name" > "$RESULTS/$name.log" 2>&1
  if grep -nE 'Traceback|Auditoria não gravada|" 5[0-9]{2} |⨯' "$RESULTS/$name.log" >&2; then
    echo "[ERRO] O serviço $name registrou erros." >&2
    [ "$RC" -ne 0 ] || RC=1
  fi
done

if [ "$RC" -ne 0 ]; then
  echo "FALHA: veja capturas, traces e logs em e2e/test-results/." >&2
  exit "$RC"
fi
echo "OK: todos os testes de interface passaram."
