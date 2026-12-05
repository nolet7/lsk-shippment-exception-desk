#!/usr/bin/env bash
# Run as root on the training VM. Accept credentials only from the terminal.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo 'Run with sudo on the VM.' >&2; exit 1; }
read -rp 'Enabled Gemini model ID from Vertex AI express mode: ' model
[[ "$model" =~ ^[a-zA-Z0-9._-]+$ ]] || exit 2
read -rsp 'Vertex AI express mode API key: ' key
echo
[[ "$key" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 2
tmp=$(mktemp /etc/lsk-poc-ai.XXXXXX)
trap 'rm -f "$tmp"' EXIT
printf 'VERTEX_MODEL=%s\nVERTEX_API_KEY=%s\n' "$model" "$key" > "$tmp"
mv -f "$tmp" /etc/lsk-poc-ai.env
systemctl restart lsk-poc
