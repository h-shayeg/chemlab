#!/usr/bin/env bash
# Encrypted database dump. Usage: backup.sh [daily|pre-deploy]
# Keeps 7 daily + 4 weekly, and the last 5 taken before deploys.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

kind="${1:-daily}"
[[ "$kind" == daily || "$kind" == pre-deploy ]] || die "unknown backup kind: $kind"
backup_dir="${BACKUP_DIR:-/srv/backups}"
recipient="${BACKUP_RECIPIENT_FILE:-/etc/chemlab/backup.pub}"
[ -s "$recipient" ] || die "no backup public key at $recipient; run server-init.sh"

umask 077
mkdir -p "$backup_dir/$kind" "$backup_dir/weekly"
out="$backup_dir/$kind/chemlab-$(date -u +%Y%m%d-%H%M%S).dump.age"
part="$out.part"
trap 'rm -f "$part"' EXIT
# shellcheck disable=SC2016  # expanded inside the container
dc exec -T postgres sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' |
  age -R "$recipient" -o "$part"
mv "$part" "$out"

# Keep the newest N files of a folder.
prune() {
  find "$1" -name 'chemlab-*.dump.age' | sort -r | tail -n +"$(($2 + 1))" | xargs -r rm --
}

if [ "$kind" = daily ]; then
  # Sunday's dump (or the first one ever) also becomes the weekly one.
  if [ "$(date -u +%u)" = 7 ] || [ -z "$(find "$backup_dir/weekly" -name 'chemlab-*.dump.age')" ]; then
    cp "$out" "$backup_dir/weekly/"
  fi
  prune "$backup_dir/daily" 7
  prune "$backup_dir/weekly" 4
else
  prune "$backup_dir/pre-deploy" 5
fi
echo "Backup written: $out"
