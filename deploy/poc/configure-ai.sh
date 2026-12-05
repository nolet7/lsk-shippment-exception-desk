#!/usr/bin/env bash
# Run as root on the training VM. Accept credentials only from the terminal.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo 'Run with sudo on the VM.' >&2; exit 1; }
provider=${1:-vertex}
case "$provider" in
  openrouter)
    read -rp 'OpenRouter model ID [openai/gpt-4o-mini]: ' model
    model=${model:-openai/gpt-4o-mini}
    [[ "$model" =~ ^[a-zA-Z0-9._-]+/[a-zA-Z0-9._:-]+$ ]] || { echo 'Expected provider/model.' >&2; exit 2; }
    prefix=OPENROUTER
    ;;
  vertex)
    read -rp 'Enabled Gemini model ID from Vertex AI express mode: ' model
    [[ "$model" =~ ^[a-zA-Z0-9._-]+$ ]] || exit 2
    prefix=VERTEX
    ;;
  *) echo 'Choose openrouter or vertex.' >&2; exit 2 ;;
esac
read -rsp "$provider API key (hidden): " key
echo
[[ "$key" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 2
tmp=$(mktemp /etc/lsk-poc-ai.XXXXXX)
trap 'rm -f "$tmp"' EXIT
printf 'LSK_AI_PROVIDER=%s\n%s_MODEL=%s\n%s_API_KEY=%s\n' "$provider" "$prefix" "$model" "$prefix" "$key" > "$tmp"
mv -f "$tmp" /etc/lsk-poc-ai.env
systemctl restart lsk-poc
