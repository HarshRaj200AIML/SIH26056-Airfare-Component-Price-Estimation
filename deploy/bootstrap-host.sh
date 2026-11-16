#!/usr/bin/env bash
# One-time bootstrap of a fresh Ubuntu 24.04 / Debian 12 host for the SIH26056 production stack.
# Idempotent; safe to re-run. Run as a sudo-capable user on the DEPLOYMENT HOST, not on a laptop.
#
#   curl -fsSL <this file> -o bootstrap-host.sh && sudo bash bootstrap-host.sh
#
# After it finishes: create /srv/sih26056/.env.production from deploy/.env.production.example,
# copy deploy/docker-compose.prod.yml + deploy/Caddyfile there, then `docker compose up -d`.
set -euo pipefail

APP_DIR=/srv/sih26056
DEPLOY_USER="${SUDO_USER:-root}"

log() { printf '\n=== %s\n' "$*"; }

log "1/6 base packages and firewall"
apt-get update -qq
apt-get install -y -qq ca-certificates curl gnupg ufw fail2ban unattended-upgrades

log "2/6 Docker Engine + Compose plugin (official convenience script)"
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com -o /tmp/get-docker.sh
  sh /tmp/get-docker.sh
  rm -f /tmp/get-docker.sh
fi
usermod -aG docker "$DEPLOY_USER"
systemctl enable --now docker
docker --version
docker compose version

log "3/6 host firewall: SSH + HTTP/HTTPS only"
ufw --force reset >/dev/null
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp comment 'ssh'
ufw allow 80/tcp comment 'http (ACME + redirect)'
ufw allow 443/tcp comment 'https'
ufw allow 443/udp comment 'http3'
ufw --force enable
ufw status verbose

log "4/6 unattended security upgrades"
dpkg-reconfigure -f noninteractive unattended-upgrades || true
systemctl enable --now fail2ban

log "5/6 application directory + backup directory"
install -d -m 750 -o root -g root "$APP_DIR"
install -d -m 750 -o root -g root "$APP_DIR/backups"
# Docker log growth is bounded per-service in the compose file; cap the daemon's own JSON logs too.
cat >/etc/docker/daemon.json <<'JSON'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "20m", "max-file": "5" },
  "live-restore": true
}
JSON
systemctl restart docker

log "6/6 next steps"
cat <<EOF
Host is ready. Still required (all manual, by design — no secrets are written by this script):
  1. DNS: point your hostname's A/AAAA record at this server's public IP.
  2. cp deploy/.env.production.example $APP_DIR/.env.production  &&  chmod 600 $APP_DIR/.env.production
     Fill in DATABASE_URL (managed Postgres, sslmode=require), API_KEY (openssl rand -hex 32),
     APP_DOMAIN and CORS_ORIGINS.
  3. cp deploy/docker-compose.prod.yml deploy/Caddyfile $APP_DIR/
  4. docker login ghcr.io  (read:packages token) and:
     cd $APP_DIR && APP_DOMAIN=\$(grep ^APP_DOMAIN .env.production | cut -d= -f2) \\
       docker compose --env-file .env.production up -d
  5. Verify: curl -fsS https://\$APP_DOMAIN/ready  and  curl -fsS https://\$APP_DOMAIN/api/v1/model-info
EOF
