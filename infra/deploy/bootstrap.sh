#!/usr/bin/env bash
# One-time setup of the EC2 host (Ubuntu, arm64). Safe to run again.
#
#   sudo bash bootstrap.sh <server-name> <deploy-public-key-file>
#
# Creates the `saathi` user that owns /opt/au-saathi and runs both services, installs Nginx,
# certbot, uv and Python 3.12, adds 2 GB of swap, installs the systemd units and the Nginx
# site, and lets the GitHub Actions deploy key log in as `saathi`. It does not write .env:
# that is copied once by hand (infra/deploy/README.md) and never by CI.
set -euo pipefail

SERVER_NAME="${1:?server name, e.g. 3-111-55-144.sslip.io}"
DEPLOY_KEY_FILE="${2:?path to the deploy public key}"
HERE="$(cd "$(dirname "$0")" && pwd)"
APP_USER=saathi
APP_HOME=/opt/au-saathi

if [[ $EUID -ne 0 ]]; then echo "run with sudo" >&2; exit 1; fi

echo "== packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q nginx rsync curl ca-certificates certbot python3-certbot-nginx

echo "== swap (2 GB; the host has 2 GB of RAM)"
if ! swapon --show | grep -q /swapfile; then
    fallocate -l 2G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile >/dev/null
    swapon /swapfile
    grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
sysctl -q -w vm.swappiness=10
echo 'vm.swappiness=10' > /etc/sysctl.d/90-au-saathi.conf

echo "== user $APP_USER"
if ! id "$APP_USER" >/dev/null 2>&1; then
    useradd --system --create-home --home-dir "$APP_HOME" --shell /bin/bash "$APP_USER"
fi
usermod -aG systemd-journal "$APP_USER"
install -d -o "$APP_USER" -g "$APP_USER" -m 750 "$APP_HOME" "$APP_HOME/app"
install -d -o "$APP_USER" -g "$APP_USER" -m 700 "$APP_HOME/.ssh"
install -o "$APP_USER" -g "$APP_USER" -m 600 "$DEPLOY_KEY_FILE" "$APP_HOME/.ssh/authorized_keys"

echo "== uv and Python 3.12 (for $APP_USER)"
if [[ ! -x "$APP_HOME/.local/bin/uv" ]]; then
    sudo -u "$APP_USER" -H bash -c 'cd ~ && curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh'
fi
# Run from the user's home: uv looks for uv.toml in the working directory.
sudo -u "$APP_USER" -H bash -c 'cd ~ && ~/.local/bin/uv python install 3.12'

echo "== the deploy user may restart the two services, nothing else"
cat > /etc/sudoers.d/au-saathi <<SUDO
$APP_USER ALL=(root) NOPASSWD: /usr/bin/systemctl restart au-bank.service, /usr/bin/systemctl restart au-agent.service
SUDO
chmod 440 /etc/sudoers.d/au-saathi
visudo -cf /etc/sudoers.d/au-saathi >/dev/null

echo "== systemd units"
install -m 644 "$HERE/systemd/au-bank.service" "$HERE/systemd/au-agent.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable au-bank.service au-agent.service >/dev/null

echo "== nginx site for $SERVER_NAME"
SITE=/etc/nginx/sites-available/au-saathi
if [[ ! -f "$SITE" ]] || ! grep -q "managed by Certbot" "$SITE"; then
    sed "s/SERVER_NAME/$SERVER_NAME/" "$HERE/nginx/au-saathi.conf" > "$SITE"
else
    echo "   $SITE has certbot's TLS block; left as it is (edit by hand to change it)"
fi
ln -sf "$SITE" /etc/nginx/sites-enabled/au-saathi
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl reload nginx

echo "== done. Next: copy .env to $APP_HOME/app/.env (owner $APP_USER, mode 600), then deploy."
