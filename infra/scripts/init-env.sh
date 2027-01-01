#!/usr/bin/env bash
# Creates .env on the server. Secrets are typed or generated here and never leave it.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
[ ! -e .env ] || die ".env already exists; edit it with: nano $ROOT/.env"

read -rp "Domain (example: lab.example.com): " domain
domain="${domain#http://}"
domain="${domain#https://}"
domain="${domain%%/*}"
[ -n "$domain" ] || die "domain is required"
read -rp "Your email (for the HTTPS certificate): " email
[[ "$email" == *@* ]] || die "a valid email is required"
read -rp "Bot username (without @): " bot_username
bot_username="${bot_username#@}"
[ -n "$bot_username" ] || die "bot username is required"
read -rsp "Bot token from BotFather (hidden while typing): " bot_token
echo
[[ "$bot_token" =~ ^[0-9]+:[A-Za-z0-9_-]+$ ]] || die "that does not look like a bot token"
read -rp "Required channel, like @mychannel (empty = no channel lock): " channel
channel_url=""
if [[ "$channel" == @* ]]; then
  channel_url="https://t.me/${channel#@}"
elif [ -n "$channel" ]; then
  read -rp "Invite link of that channel: " channel_url
fi

read -rp "Your numeric Telegram id, for the admin panel (empty = no admin): " admin_ids
admin_ids="${admin_ids// /}"
[[ "$admin_ids" =~ ^([0-9]+(,[0-9]+)*)?$ ]] || die "use digits only (several ids: comma between them)"

jwt_secret="$(openssl rand -hex 32)"
webhook_secret="$(openssl rand -hex 32)"
db_password="$(openssl rand -hex 24)"
s3_access_key="$(openssl rand -hex 12)"
s3_secret_key="$(openssl rand -hex 32)"

umask 077
cat >.env <<ENV
COMPOSE_FILE=compose.yml:compose.prod.yml
APP_ENV=prod
DOMAIN=$domain
ACME_EMAIL=$email
TELEGRAM_BOT_TOKEN=$bot_token
TELEGRAM_BOT_USERNAME=$bot_username
TELEGRAM_WEBHOOK_SECRET=$webhook_secret
JWT_SECRET=$jwt_secret
POSTGRES_PASSWORD=$db_password
S3_ACCESS_KEY=$s3_access_key
S3_SECRET_KEY=$s3_secret_key
REQUIRED_CHANNEL_ID=$channel
CHANNEL_URL=$channel_url
ADMIN_TELEGRAM_IDS=$admin_ids
ENV
echo "Saved $ROOT/.env"
