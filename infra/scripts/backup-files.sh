#!/usr/bin/env bash
# Encrypted copy of the uploaded files. Called by backup.sh.
# Each run writes only what is new or changed into one archive, with a list of its
# contents next to it. Archives are never pruned: an older dump may need any of them.
# So a file the cleanup has removed from the store is still in the archives.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

recipient="${BACKUP_RECIPIENT_FILE:-/etc/chemlab/backup.pub}"
files_dir="${BACKUP_DIR:-/srv/backups}/files"
store() {
  dc run --rm -T --no-deps api python -m app.modules.storage.backup "$@"
}

umask 077
mkdir -p "$files_dir"
work="$(mktemp -d)"
out=""
trap 'rm -rf "$work"; [ -z "$out" ] || rm -f "$out.part"' EXIT

dc up -d --wait storage
store list </dev/null | LC_ALL=C sort >"$work/stored"

# Only archives made for the current key count: after a key change, everything is copied again.
key_id="$(key_id "$(cat "$recipient")")"
for list in "$files_dir"/files-*-"$key_id".list; do
  if [ -f "${list%.list}.tar.age" ]; then cat "$list"; fi
done | LC_ALL=C sort -u >"$work/saved"

LC_ALL=C comm -23 "$work/stored" "$work/saved" >"$work/new"
count="$(wc -l <"$work/new")"
if [ "$count" -eq 0 ]; then
  echo "Files: nothing new to back up"
  exit 0
fi

name="files-$(date -u +%Y%m%d-%H%M%S)-$key_id"
out="$files_dir/$name.tar.age"
store pack <"$work/new" | age -R "$recipient" -o "$out.part"
mv "$out.part" "$out"
cp "$work/new" "$files_dir/$name.list"
echo "Files backed up: $count in $out"
