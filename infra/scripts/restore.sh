#!/usr/bin/env bash
# Usage: restore.sh <backup.dump.age> <key file> [--replace]
# Without --replace it only proves that the backup can be restored.
# With --replace the backup becomes the live database; the old one is kept as <name>_old.
set -euo pipefail
[ $# -ge 2 ] || { echo "usage: restore.sh <backup.dump.age> <key file> [--replace]" >&2; exit 1; }
# Resolve before lib.sh moves to the repo root.
backup="$(realpath -- "$1")"
key="$(realpath -- "$2")"
mode="${3:-}"
source "$(dirname "$(realpath -- "${BASH_SOURCE[0]}")")/lib.sh"
[ -f "$backup" ] || die "backup not found: $1"
[ -f "$key" ] || die "key file not found: $2"
[[ -z "$mode" || "$mode" == --replace ]] || die "unknown option: $mode"

dc up -d --wait postgres
db="$(dc exec -T postgres printenv POSTGRES_DB </dev/null)"
tmp="${db}_restore"
old="${db}_old"

# exec forwards stdin, which would swallow the "yes" asked for below.
psql_admin() {
  # shellcheck disable=SC2016  # expanded inside the container
  dc exec -T postgres sh -c 'PGOPTIONS="-c client_min_messages=warning" psql -v ON_ERROR_STOP=1 -qtA -U "$POSTGRES_USER" -d "$1" -c "$2"' sh "$@" </dev/null
}

psql_admin postgres "DROP DATABASE IF EXISTS $tmp WITH (FORCE)"
psql_admin postgres "CREATE DATABASE $tmp"
trap 'psql_admin postgres "DROP DATABASE IF EXISTS $tmp WITH (FORCE)" || true' EXIT

# shellcheck disable=SC2016
age -d -i "$key" "$backup" |
  dc exec -T postgres sh -c 'pg_restore --exit-on-error --no-owner -U "$POSTGRES_USER" -d "$1"' sh "$tmp"

echo "Restored rows:"
for table in users workspaces projects samples test_runs; do
  echo "  $table: $(psql_admin "$tmp" "SELECT count(*) FROM $table")"
done

if [ "$mode" != --replace ]; then
  echo "OK: this backup can be restored. The live database was not touched."
  exit 0
fi

read -rp "Replace the live database with this backup? Type yes: " answer
[ "$answer" = yes ] || die "cancelled"

dc stop api bot
psql_admin postgres "DROP DATABASE IF EXISTS $old WITH (FORCE)"
if [ -n "$(psql_admin postgres "SELECT 1 FROM pg_database WHERE datname = '$db'")" ]; then
  psql_admin postgres "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$db'" >/dev/null
  psql_admin postgres "ALTER DATABASE $db RENAME TO $old"
fi
psql_admin postgres "ALTER DATABASE $tmp RENAME TO $db"
# Starting runs the migrations, so an older backup is upgraded too.
dc up -d --wait
echo "Done. The previous database is kept as $old."
