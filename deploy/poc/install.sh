#!/usr/bin/env bash
set -euo pipefail
archive=$1
test -r /var/lib/lsk-legacy/registers.db || { echo 'Deploy and seed legacy first.' >&2; exit 1; }
exec 9>/run/lock/lsk-poc-install
flock 9
install -d /opt/lsk-poc/releases
release=$(mktemp -d /opt/lsk-poc/releases/release.XXXXXXXX)
chmod 755 "$release"
tar --no-same-owner -xzf "$archive" -C "$release"
chmod -R a+rX "$release"
python3 -m venv "$release/venv"
"$release/venv/bin/pip" install -r "$release/deploy/poc/requirements.txt"
if [[ ! -f /etc/lsk-poc.env ]]; then
  (umask 077; printf 'REVIEW_PASSWORD=%s\n' "$(openssl rand -hex 24)" > /etc/lsk-poc.env)
fi
previous=$(readlink /opt/lsk-poc/current || true)
activate() {
  ln -sfn "$1" /opt/lsk-poc/next
  mv -Tf /opt/lsk-poc/next /opt/lsk-poc/current
  install -m 644 "$1/deploy/poc/lsk-poc.service" /etc/systemd/system/lsk-poc.service
  systemctl daemon-reload
  systemctl enable lsk-poc
  systemctl restart lsk-poc
}
activate "$release"
source /etc/lsk-poc.env
# curl may reopen its netrc on retry; process substitution supplies a one-shot pipe.
netrc=$(mktemp)
trap 'rm -f "$netrc"' EXIT
printf 'machine 127.0.0.1 login viewer password %s\n' "$REVIEW_PASSWORD" > "$netrc"
check_page() {
  curl --noproxy '*' --netrc-file "$netrc" --connect-timeout 3 --max-time 30 \
    --retry 15 --retry-delay 1 --retry-connrefused -fsS "http://127.0.0.1:8110/$1" >/dev/null
}
if ! check_page "" || ! check_page knowledge || ! check_page observability; then
  echo "PoC readiness failed. Inspect: sudo journalctl -u lsk-poc -n 60 --no-pager" >&2
  if [[ -n "$previous" ]]; then activate "$previous"; else systemctl stop lsk-poc; fi
  exit 1
fi
echo 'Read-only PoC queue, knowledge base and observability pages are responding on port 8110.'
