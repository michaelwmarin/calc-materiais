#!/usr/bin/env bash
# Backup local do PostgreSQL do CalcMateriais: gera, valida e só então guarda o arquivo.
#
# O .env NÃO entra no backup. Guarde a SECRET_KEY à parte: sem ela, os segredos de 2FA e a senha SMTP
# que estão no banco não podem ser abertos em outra instalação.
# A cópia fica nesta máquina. Para proteger contra a perda do servidor, copie-a para outro lugar.
#
# Variáveis de ambiente, todas opcionais:
#   BACKUP_DIR              pasta dos backups (padrão: ~/calcmateriais-backups)
#   BACKUP_RETENTION_DAYS   apaga os backups desta pasta com mais dias que isso; 0 guarda todos (padrão: 14)
#   POSTGRES_SERVICE        serviço do banco no Compose (padrão: postgres)
#   COMPOSE_FILE            arquivo do Compose, como docker-compose.ghcr.yml
set -euo pipefail
umask 077

case "${1:-}" in
  "") ;;
  -h|--help) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p}' "${BASH_SOURCE[0]}"; exit 0 ;;
  *) echo "[ERRO] Opção desconhecida: $1. Use --help." >&2; exit 1 ;;
esac

BACKUP_DIR="${BACKUP_DIR:-$HOME/calcmateriais-backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
SERVICE="${POSTGRES_SERVICE:-postgres}"
if ! [[ "$RETENTION_DAYS" =~ ^[0-9]{1,5}$ ]]; then
  echo "[ERRO] BACKUP_RETENTION_DAYS deve ser um número inteiro de dias." >&2
  exit 1
fi

mkdir -p "$BACKUP_DIR"
BACKUP_DIR="$(cd "$BACKUP_DIR" && pwd)"
cd "$(dirname "${BASH_SOURCE[0]}")/.."

OUT_FILE="$BACKUP_DIR/calcmateriais_$(date +%Y-%m-%d_%H-%M-%S).dump"
TMP_FILE=""
STEP="obter a trava (há outro backup em execução?)"
finish() {
  local rc=$?
  trap - EXIT
  [ -z "$TMP_FILE" ] || rm -f "$TMP_FILE"
  [ "$rc" -eq 0 ] || echo "[ERRO] Falha ao $STEP." >&2
  exit "$rc"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

exec 9>"$BACKUP_DIR/.backup.lock"
flock -n 9
TMP_FILE="$(mktemp "$BACKUP_DIR/.calcmateriais.XXXXXX")"

STEP="gerar o dump"
docker compose exec -T "$SERVICE" sh -c 'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' </dev/null >"$TMP_FILE"

STEP="validar o índice do dump"
TOC="$(docker compose exec -T "$SERVICE" pg_restore -l <"$TMP_FILE")"
TABLES="$(grep -c ' TABLE DATA ' <<<"$TOC" || true)"
grep -q ' TABLE DATA public users ' <<<"$TOC"

# O índice fica no início do arquivo: só a leitura completa acusa dados cortados ou corrompidos
STEP="validar os dados do dump"
docker compose exec -T "$SERVICE" pg_restore -f /dev/null <"$TMP_FILE"

STEP="gravar o arquivo final"
sync "$TMP_FILE"
mv -n "$TMP_FILE" "$OUT_FILE"
[ ! -e "$TMP_FILE" ]

echo "Backup concluído: $OUT_FILE ($(stat -c %s "$OUT_FILE") bytes, $TABLES tabelas)"

# Só chega aqui com um backup novo e válido
STEP="remover os backups antigos"
if [ "$((10#$RETENTION_DAYS))" -gt 0 ]; then
  find "$BACKUP_DIR" -maxdepth 1 -type f -name 'calcmateriais_*.dump' -mtime +"$((10#$RETENTION_DAYS))" \
    -print -delete | sed 's/^/Backup antigo removido: /'
fi
