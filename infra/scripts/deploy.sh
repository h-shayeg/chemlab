#!/usr/bin/env bash
# First install and every update: pull, back up, build, start, register the webhook.
# --no-pull deploys the code that is already here (used after editing .env).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

if [ "${1:-}" != "--no-pull" ]; then
  git pull --ff-only
  exec bash "$ROOT/infra/scripts/deploy.sh" --no-pull # run the updated script
fi
[ -f .env ] || die "no .env; run infra/scripts/init-env.sh first"
domain="$(env_value DOMAIN)"
[ -n "$domain" ] || die "DOMAIN is empty in .env"

# Back up before migrations touch an existing database.
if [ -n "$(dc ps -q --status running postgres)" ]; then
  bash infra/scripts/backup.sh pre-deploy
fi

dc build
dc up -d --wait --remove-orphans
# The Caddyfile is a single-file mount; recreate so a changed file is picked up.
dc up -d --wait --no-deps --force-recreate caddy

dc exec -T bot python -m app.bot set-webhook </dev/null ||
  die "the app is up, but Telegram did not accept the webhook; check the bot token and run deploy.sh --no-pull"

curl -fsS --retry 20 --retry-delay 3 --retry-all-errors \
  --resolve "$domain:443:127.0.0.1" "https://$domain/api/v1/readyz" ||
  die "no valid HTTPS answer for $domain; check the DNS record, then see: docker compose logs caddy"
echo
docker image prune -f >/dev/null
echo "Deployed: https://$domain"
