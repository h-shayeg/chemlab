# shellcheck shell=bash
# Shared by the server scripts. Source it, do not run it.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 1

die() {
  echo "ERROR: $*" >&2
  exit 1
}

dc() {
  docker compose -f compose.yml -f compose.prod.yml "$@"
}

# Short id of a backup public key; file archives carry it in their name.
key_id() {
  printf '%s' "$1" | tr -d '[:space:]' | sha256sum | cut -c1-12
}

# Value of one key in .env (empty if missing).
env_value() {
  sed -n "s/^$1=//p" .env | tail -n 1
}
