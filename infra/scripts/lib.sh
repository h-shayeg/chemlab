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

# Value of one key in .env (empty if missing).
env_value() {
  sed -n "s/^$1=//p" .env | tail -n 1
}
