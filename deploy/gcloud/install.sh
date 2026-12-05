#!/usr/bin/env bash
# Runs on a dedicated Debian 12 training VM as root.
set -euo pipefail
archive=$1
exec 9>/run/lock/lsk-legacy-install
flock 9
export DEBIAN_FRONTEND=noninteractive
apt-get -o DPkg::Lock::Timeout=180 update -qq
apt-get -o DPkg::Lock::Timeout=180 install -y -qq python3-venv openssl
id lsk-legacy >/dev/null 2>&1 || useradd --system --user-group --home-dir /var/lib/lsk-legacy --shell /usr/sbin/nologin lsk-legacy
install -d /opt/lsk-legacy/releases
release=$(mktemp -d /opt/lsk-legacy/releases/deploy.XXXXXXXX)
chmod 755 "$release"
tar --no-same-owner -xzf "$archive" -C "$release"
chmod -R a+rX "$release"
python3 -m venv "$release/venv"
"$release/venv/bin/pip" install --disable-pip-version-check -r "$release/deploy/gcloud/requirements.txt"
if [[ ! -f /etc/lsk-legacy.env ]]; then
  (umask 077; printf 'OPERATIONS_PASSWORD=%s\n' "$(openssl rand -hex 24)" > /etc/lsk-legacy.env)
fi
set -a
source /etc/lsk-legacy.env
set +a
previous=$(readlink -f /opt/lsk-legacy/current || true)
activate() {
  ln -sfn "$1" /opt/lsk-legacy/next
  mv -Tf /opt/lsk-legacy/next /opt/lsk-legacy/current
  install -m 644 "$1/deploy/gcloud/lsk-legacy.service" /etc/systemd/system/lsk-legacy.service
  systemctl daemon-reload
  systemctl enable --now lsk-legacy
  systemctl restart lsk-legacy
}
rollback() {
  if [[ -d "$previous" && "$previous" != "$release" ]]; then
    activate "$previous"
  else
    systemctl stop lsk-legacy || true
  fi
}
trap rollback ERR
activate "$release"
case_id=$(python3 "$release/deploy/gcloud/smoke.py")
systemctl restart lsk-legacy
python3 "$release/deploy/gcloud/smoke.py" --verify-case "$case_id"
echo "Verified five registers, write conflict, and persistence after service restart."
