#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
[[ -f .env ]] || { echo '请先配置 deploy/.env' >&2; exit 1; }
if [[ ! -e langfuse/.env ]]; then
  tmp=$(mktemp langfuse/.init.XXXXXX)
  trap 'rm -f "$tmp"' EXIT
  while IFS= read -r line || [[ -n "$line" ]]; do
    if [[ "$line" =~ ^LF_[A-Z_]+=$ ]]; then
      line+="$(openssl rand -hex 32)"
    fi
    printf '%s\n' "$line"
  done < langfuse/.env.example > "$tmp"
  mv -n "$tmp" langfuse/.env
fi
compose=(docker compose --env-file .env --env-file langfuse/.env
         -f docker-compose.yaml -f docker-compose.langfuse.yaml)
if (( $# )); then
  exec "${compose[@]}" "$@"
fi
"${compose[@]}" config -q
"${compose[@]}" up -d --build --wait --wait-timeout 720
"${compose[@]}" ps -a
