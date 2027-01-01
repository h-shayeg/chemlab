#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 24.04 server. Safe to run again.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
[ "$(id -u)" = 0 ] || die "run as root"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl git openssl age rsync ufw fail2ban unattended-upgrades cron
if ! docker compose version >/dev/null 2>&1; then
  apt-get install -y docker.io docker-compose-v2 docker-buildx
fi
systemctl enable --now docker fail2ban cron

# Open the SSH port that is really in use, so the firewall cannot lock us out.
# The port of this very session, plus whatever sshd is configured with.
ssh_ports="$(
  {
    echo "${SSH_CONNECTION:-}" | awk '{print $4}'
    sshd -T 2>/dev/null | awk '$1 == "port" {print $2}' || true
  } | sed '/^$/d' | sort -u
)"
for port in ${ssh_ports:-22} 80 443; do
  ufw allow "$port/tcp"
done
ufw allow 443/udp
ufw --force enable

key=/root/chemlab-backup.key
pub=/etc/chemlab/backup.pub
if [ ! -s "$pub" ]; then
  mkdir -p /etc/chemlab
  (umask 077 && age-keygen -o "$key")
  age-keygen -y "$key" >"$pub"
fi

# 23:30 UTC is 03:00 in Tehran.
cat >/etc/cron.d/chemlab-backup <<CRON
30 23 * * * root /bin/bash $ROOT/infra/scripts/backup.sh >>/var/log/chemlab-backup.log 2>&1
CRON

echo
echo "Server is ready."
if [ -f "$key" ]; then
  echo "IMPORTANT: save the backup key below in a password manager, then delete it:"
  echo "  cat $key"
  echo "  rm $key"
fi
