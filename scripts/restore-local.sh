#!/usr/bin/env bash
# Restaura um backup do CalcMateriais. SUBSTITUI os dados atuais do banco.
#
#   ./scripts/restore-local.sh ARQUIVO.dump                       só valida e mostra o que seria feito
#   ./scripts/restore-local.sh ARQUIVO.dump --confirm NOME_DO_BANCO   restaura
#
# SECRET_KEY: o backup não traz o .env. Os segredos de 2FA e a senha SMTP do banco só abrem com a mesma
# SECRET_KEY da instalação de origem. Em outra VM, copie-a para o .env ANTES de iniciar o backend. Sem ela,
# será preciso remover o 2FA de cada conta e salvar de novo a senha SMTP.
#
# Antes de restaurar, pare o backend (docker compose stop backend): com conexões abertas, o script recusa.
# Se o banco já tiver tabelas, uma cópia do estado atual é salva pelo backup-local.sh.
# A restauração é uma transação única: se falhar, o banco fica como estava.
# Se o banco tiver tabelas que o backup não conhece, por ser de uma versão mais nova, a restauração pode ser
# recusada pelo PostgreSQL; nesse caso, restaure em um banco vazio.
#
# Variáveis de ambiente, todas opcionais: POSTGRES_SERVICE e COMPOSE_FILE, como no backup-local.sh, e
# BACKUP_DIR, a pasta da cópia do estado atual.
set -euo pipefail

usage() { sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p}' "${BASH_SOURCE[0]}"; }
fail() { echo "[ERRO] $*" >&2; exit 1; }

DUMP=""
CONFIRM=""
while [ $# -gt 0 ]; do
  case "$1" in
    --confirm) [ $# -ge 2 ] || fail "--confirm exige o nome do banco."; CONFIRM="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    -*) fail "Opção desconhecida: $1. Use --help." ;;
    *) [ -z "$DUMP" ] || fail "Informe um único arquivo."; DUMP="$1"; shift ;;
  esac
done
[ -n "$DUMP" ] || { usage >&2; exit 1; }
[ -f "$DUMP" ] && [ -r "$DUMP" ] || fail "Arquivo não encontrado ou sem permissão de leitura: $DUMP"
DUMP="$(cd "$(dirname "$DUMP")" && pwd)/$(basename "$DUMP")"

SERVICE="${POSTGRES_SERVICE:-postgres}"
SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ -z "${BACKUP_DIR:-}" ] || { mkdir -p "$BACKUP_DIR"; BACKUP_DIR="$(cd "$BACKUP_DIR" && pwd)"; export BACKUP_DIR; }
cd "$SCRIPTS_DIR/.."

query() {
  docker compose exec -T "$SERVICE" sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -qAt' <<<"$1"
}

TOC="$(docker compose exec -T "$SERVICE" pg_restore -l <"$DUMP")" || fail "O arquivo não é um backup válido."
grep -q ' TABLE DATA public users ' <<<"$TOC" || fail "O arquivo não é um backup do CalcMateriais."
docker compose exec -T "$SERVICE" pg_restore -f /dev/null <"$DUMP" || fail "O backup está cortado ou corrompido."
DUMP_TABLES="$(grep -c ' TABLE DATA ' <<<"$TOC")"

DATABASE="$(query 'select current_database()')"
COUNT_TABLES="select count(*) from pg_tables where schemaname = 'public'"
CURRENT_TABLES="$(query "$COUNT_TABLES")"

echo "Backup:         $DUMP"
echo "                $(sed -n 's/^; *Archive created at /criado em /p' <<<"$TOC"), $DUMP_TABLES tabelas"
echo "Banco de destino: $DATABASE, com $CURRENT_TABLES tabelas"

if [ -z "$CONFIRM" ]; then
  echo "Nada foi alterado. Para SUBSTITUIR os dados atuais, repita com: --confirm $DATABASE"
  exit 2
fi
[ "$CONFIRM" = "$DATABASE" ] || fail "--confirm recebeu \"$CONFIRM\", mas o banco de destino é \"$DATABASE\". Nada foi alterado."

CLIENTS="$(query "select count(*) from pg_stat_activity where datname = current_database() and backend_type = 'client backend' and pid <> pg_backend_pid()")"
[ "$CLIENTS" = "0" ] || fail "Há $CLIENTS conexão(ões) abertas no banco. Pare o backend antes: docker compose stop backend. Nada foi alterado."

if [ "$CURRENT_TABLES" != "0" ]; then
  echo "Salvando o estado atual antes de restaurar..."
  # Sem retenção: a limpeza poderia apagar o próprio arquivo que será restaurado
  BACKUP_RETENTION_DAYS=0 "$SCRIPTS_DIR/backup-local.sh" || fail "Sem a cópia do estado atual, a restauração não continua. Nada foi alterado."
fi

echo "Restaurando em $DATABASE..."
docker compose exec -T "$SERVICE" sh -c \
  'exec pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --no-privileges --exit-on-error --single-transaction' \
  <"$DUMP" || fail "A restauração falhou e foi desfeita. O banco está como antes."

echo "Restauração concluída: $(query "$COUNT_TABLES") tabelas, migração $(query 'select version_num from alembic_version')."
echo "Confira a SECRET_KEY do .env, inicie o backend (docker compose start backend) e, se o backup for de uma"
echo "versão anterior do sistema, aplique as migrações: docker compose exec backend alembic upgrade head"
