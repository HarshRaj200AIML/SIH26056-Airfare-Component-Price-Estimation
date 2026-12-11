#!/usr/bin/env bash
# Reproducible host provisioning for the SIH26056 stack — cloud VPS or local machine.
#
#   sudo bash deploy/bootstrap-host.sh
#
# Design rules:
#   * Docker CE comes from Docker's own apt repository, NOT `curl … | sh`. Piping a moving script into
#     a root shell is unreviewable and unreproducible; here every package is pinned to an exact version
#     and held, the repository key is pinned by SHA-256, and the signing chain is checked by apt.
#   * Idempotent: re-running converges instead of reinstalling.
#   * Works without a cloud account or a domain — see "local host" at the end of the run.
#
# Targets Ubuntu 24.04 (noble). The default pins below are the versions published in Docker's
# `stable/binary-amd64/Packages` index for noble, read on 2026-11-16. Refresh them deliberately
# (see "Updating the pins" at the bottom) rather than letting an unattended upgrade move the host.
set -euo pipefail

# ---------------------------------------------------------------------------- configuration
APP_DIR="${APP_DIR:-/srv/sih26056}"
DEPLOY_USER="${DEPLOY_USER:-${SUDO_USER:-$(id -un)}}"

DOCKER_CE_VERSION="${DOCKER_CE_VERSION:-5:29.10.0-1~ubuntu.24.04~noble}"
DOCKER_CE_CLI_VERSION="${DOCKER_CE_CLI_VERSION:-5:29.10.0-1~ubuntu.24.04~noble}"
CONTAINERD_VERSION="${CONTAINERD_VERSION:-2.4.2-4~ubuntu.24.04~noble}"
BUILDX_VERSION="${BUILDX_VERSION:-0.39.0-1~ubuntu.24.04~noble}"
COMPOSE_VERSION="${COMPOSE_VERSION:-5.7.1-1~ubuntu.24.04~noble}"

# SHA-256 of https://download.docker.com/linux/ubuntu/gpg (ASCII-armoured, 3817 bytes, fetched
# 2026-11-16). If Docker rotates the key the check fails loudly and you decide what to trust.
DOCKER_GPG_SHA256="${DOCKER_GPG_SHA256:-1500c1f56fa9e26b9b8f42452a553675796ade0807cdce11975eb98170b3a570}"
KEYRING=/etc/apt/keyrings/docker.asc
DAEMON_JSON=/etc/docker/daemon.json

log() { printf '\n=== %s\n' "$*"; }
fail() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------------------- preconditions
[ "$(id -u)" -eq 0 ] || fail "run as root: sudo bash $0"

[ -r /etc/os-release ] || fail "/etc/os-release is missing; this script targets Ubuntu 24.04."
# shellcheck disable=SC1091
. /etc/os-release
[ "${ID:-}" = "ubuntu" ] || fail "designed for Ubuntu 24.04 (noble); this host is '${ID:-unknown}'. Install Docker CE yourself and skip step 1."

case "${VERSION_CODENAME:-}" in
  noble) : ;;
  *) fail "the default package pins target Ubuntu 24.04 'noble'; this host is '${VERSION_CODENAME:-unknown}'. Re-run with DOCKER_*_VERSION overrides taken from https://download.docker.com/linux/ubuntu/dists/${VERSION_CODENAME:-noble}/stable/binary-$(dpkg --print-architecture)/Packages" ;;
esac

ARCH="$(dpkg --print-architecture)"
case "$ARCH" in amd64 | arm64) : ;; *) fail "unsupported architecture: $ARCH" ;; esac

IS_SYSTEMD=0
[ "$(ps -p 1 -o comm= 2>/dev/null || true)" = "systemd" ] && IS_SYSTEMD=1

log "host: $PRETTY_NAME ($ARCH) · app dir: $APP_DIR · deploy user: $DEPLOY_USER"

# ---------------------------------------------------------------------------- 1. Docker, pinned
log "1/7 Docker CE $DOCKER_CE_VERSION from Docker's apt repository"

apt-get update -qq
apt-get install -y -qq ca-certificates curl gnupg >/dev/null

if [ ! -s "$KEYRING" ] || [ "$(sha256sum "$KEYRING" | cut -d' ' -f1)" != "$DOCKER_GPG_SHA256" ]; then
  tmp_key="$(mktemp)"
  curl -fsSL --proto '=https' --tlsv1.2 https://download.docker.com/linux/ubuntu/gpg -o "$tmp_key"
  actual="$(sha256sum "$tmp_key" | cut -d' ' -f1)"
  if [ "$actual" != "$DOCKER_GPG_SHA256" ]; then
    rm -f "$tmp_key"
    fail "Docker repository key changed (sha256 $actual, expected $DOCKER_GPG_SHA256).\n  Verify the new key out-of-band, then update DOCKER_GPG_SHA256 before re-running."
  fi
  install -d -m 0755 /etc/apt/keyrings
  install -m 0644 "$tmp_key" "$KEYRING"
  rm -f "$tmp_key"
  echo "repository key verified and installed"
else
  echo "repository key already installed and verified"
fi

cat >/etc/apt/sources.list.d/docker.list <<EOF
deb [arch=${ARCH} signed-by=${KEYRING}] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable
EOF
apt-get update -qq

packages=(
  "docker-ce=${DOCKER_CE_VERSION}"
  "docker-ce-cli=${DOCKER_CE_CLI_VERSION}"
  "containerd.io=${CONTAINERD_VERSION}"
  "docker-buildx-plugin=${BUILDX_VERSION}"
  "docker-compose-plugin=${COMPOSE_VERSION}"
)

# Fail before touching the system if any pinned version is unavailable in this repository.
apt-get install -y --simulate "${packages[@]}" >/dev/null \
  || fail "pinned Docker packages are not available from the configured repository. Check the version strings against https://download.docker.com/linux/ubuntu/dists/${VERSION_CODENAME}/stable/binary-${ARCH}/Packages"

current="$(dpkg-query -W -f='${Version}' docker-ce 2>/dev/null || echo none)"
if [ "$current" = "$DOCKER_CE_VERSION" ]; then
  echo "docker-ce $current already installed at the pinned version"
else
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --allow-downgrades "${packages[@]}"
fi
# Held packages cannot drift on an unattended upgrade; moving versions is a deliberate act.
apt-mark hold docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin >/dev/null
echo "installed and held: $(dpkg-query -W -f='${Package} ${Version}\n' docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin | tr '\n' ' ')"

# ---------------------------------------------------------------------------- 2. daemon config
log "2/7 daemon configuration (bounded logs, live-restore)"
install -d -m 0755 /etc/docker
cat >"$DAEMON_JSON" <<'JSON'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "20m", "max-file": "5" },
  "live-restore": true
}
JSON
python3 -m json.tool "$DAEMON_JSON" >/dev/null || fail "$DAEMON_JSON is not valid JSON"

if [ "$IS_SYSTEMD" -eq 1 ]; then
  systemctl enable --now docker
  systemctl restart docker
  systemctl is-active --quiet docker || fail "docker service did not become active (journalctl -u docker)"
  docker --version
  docker compose version
else
  echo "no systemd on this host (container/CI environment?); start the daemon yourself:"
  echo "  dockerd >/var/log/dockerd.log 2>&1 &"
fi

# ---------------------------------------------------------------------------- 3. user access
log "3/7 docker group membership for $DEPLOY_USER"
if id "$DEPLOY_USER" >/dev/null 2>&1; then
  usermod -aG docker "$DEPLOY_USER"
  echo "$DEPLOY_USER added to the docker group (log out and back in for it to apply)"
else
  echo "user '$DEPLOY_USER' does not exist; skipping group membership"
fi

# ---------------------------------------------------------------------------- 4. firewall
log "4/7 host firewall (SSH + HTTP/HTTPS only)"
if command -v ufw >/dev/null 2>&1; then
  ufw --force reset >/dev/null
  ufw default deny incoming
  ufw default allow outgoing
  ufw allow 22/tcp comment 'ssh'
  ufw allow 80/tcp comment 'http (ACME + redirect)'
  ufw allow 443/tcp comment 'https'
  ufw allow 443/udp comment 'http3'
  ufw --force enable
  ufw status verbose
else
  echo "ufw is not installed; skipping. On a cloud host, restrict inbound traffic with the provider"
  echo "security group instead: 22 from your IP, 80 and 443 from everyone."
fi

# ---------------------------------------------------------------------------- 5. hardening
log "5/7 unattended security upgrades and fail2ban (best effort)"
if command -v apt-get >/dev/null 2>&1; then
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq unattended-upgrades fail2ban >/dev/null 2>&1 \
    && echo "installed" || echo "not installed (optional; the host still runs without it)"
  if [ "$IS_SYSTEMD" -eq 1 ] && command -v systemctl >/dev/null 2>&1; then
    systemctl enable --now fail2ban >/dev/null 2>&1 || true
  fi
fi

# ---------------------------------------------------------------------------- 6. app layout
log "6/7 application directory"
install -d -m 750 -o root -g root "$APP_DIR"
install -d -m 750 -o root -g root "$APP_DIR/backups"
echo "$APP_DIR ready (backups in $APP_DIR/backups)"

# ---------------------------------------------------------------------------- 7. next steps
log "7/7 next steps"
cat <<EOF
Cloud VPS (public domain):
  1. DNS: point the hostname's A/AAAA record at this server's public IP.
  2. cp deploy/.env.production.example $APP_DIR/.env.production && chmod 600 $APP_DIR/.env.production
     Set DATABASE_URL (sslmode=require), API_KEY (\`openssl rand -hex 32\`), APP_DOMAIN, CORS_ORIGINS, and
     TRUSTED_PROXY_IPS to the private range of the web/edge containers (e.g. 172.16.0.0/12) so the
     per-client rate limiter sees real client addresses, not one shared proxy address.
  3. cp deploy/docker-compose.prod.yml $APP_DIR/docker-compose.yml && cp deploy/Caddyfile $APP_DIR/
     (it must be named docker-compose.yml for plain `docker compose` to discover it)
  4. cd $APP_DIR && API_IMAGE=<released image> docker compose --env-file .env.production up -d
  5. Verify: curl -fsS https://\$APP_DOMAIN/ready

Local host (no domain, no cloud account):
  1. Same .env.production, with APP_DOMAIN=localhost and CORS_ORIGINS=https://localhost
  2. From the repository root:
       API_IMAGE=${API_IMAGE:-local-api:dev} \\
       docker compose -f deploy/docker-compose.prod.yml -f deploy/docker-compose.local.yml \\
         --env-file deploy/.env.production up -d --build
  3. Verify: curl -k https://localhost/ready   (Caddy uses its internal CA locally)

Updating the pins (deliberate, reviewed step):
  curl -fsS https://download.docker.com/linux/ubuntu/dists/noble/stable/binary-amd64/Packages \\
    | awk '/^Package: docker-ce$/{p=1} p&&/^Version:/{print; p=0}'
  then update DOCKER_*_VERSION above, commit, and re-run — the host converges to the new pin.
EOF
