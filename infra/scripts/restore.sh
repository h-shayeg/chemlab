#!/usr/bin/env bash
# Usage: restore.sh <backup.dump.age> <key file> [--replace]
# Without --replace it only proves that the backup can be restored.
# With --replace the backup becomes the live database; the old one is kept as <name>_old,
# and the uploaded files from ../files (next to the dump's folder) are put back.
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

# Read every file archive made for this key to the end, and check that no file is missing.
files_dir="$(dirname "$(dirname "$backup")")/files"
key_id="$(key_id "$(age-keygen -y "$key")")"
archives=()
for archive in "$files_dir"/files-*-"$key_id".tar.age; do
  if [ -f "$archive" ]; then archives+=("$archive"); fi
done
work="$(mktemp -d)"
trap 'rm -rf "$work"; psql_admin postgres "DROP DATABASE IF EXISTS $tmp WITH (FORCE)" || true' EXIT
: >"$work/found"
for archive in ${archives[@]+"${archives[@]}"}; do
  age -d -i "$key" "$archive" | tar --warning=no-unknown-keyword -tvf - |
    awk '{print $NF, $3}' >>"$work/found"
done
psql_admin "$tmp" "SELECT storage_key || ' ' || size_bytes FROM files WHERE status = 'ready'" |
  sed '/^$/d' | LC_ALL=C sort >"$work/needed"
needed="$(wc -l <"$work/needed")"
missing="$(LC_ALL=C comm -23 "$work/needed" <(LC_ALL=C sort -u "$work/found") | wc -l)"
echo "  files: $needed, of which missing from the backup: $missing"

if [ "$mode" != --replace ]; then
  [ "$missing" -eq 0 ] || die "some files are not in $files_dir; the database part is fine"
  echo "OK: this backup can be restored. The live data was not touched."
  exit 0
fi

read -rp "Replace the live data with this backup? Type yes: " answer
[ "$answer" = yes ] || die "cancelled"

# Files first: adding them is harmless, so a failure here leaves the database as it was.
if [ "${#archives[@]}" -gt 0 ]; then
  dc up -d --wait storage
  for archive in "${archives[@]}"; do # oldest first, so a newer copy wins
    age -d -i "$key" "$archive" |
      dc run --rm -T --no-deps api python -m app.modules.storage.backup load
  done
fi

dc stop api bot worker
psql_admin postgres "DROP DATABASE IF EXISTS $old WITH (FORCE)"
if [ -n "$(psql_admin postgres "SELECT 1 FROM pg_database WHERE datname = '$db'")" ]; then
  psql_admin postgres "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$db'" >/dev/null
  psql_admin postgres "ALTER DATABASE $db RENAME TO $old"
fi
psql_admin postgres "ALTER DATABASE $tmp RENAME TO $db"
# Starting runs the migrations, so an older backup is upgraded too.
dc up -d --wait
# The restore put back every file ever backed up, so let the cleanup look at deleted ones again.
psql_admin "$db" "UPDATE files SET purged_at = NULL WHERE purged_at IS NOT NULL" >/dev/null
echo "Done. The previous database is kept as $old."
