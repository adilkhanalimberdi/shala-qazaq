#!/usr/bin/env bash
# Build the keyboard image from the local data/ folder and run it on the server.
#   infra/keyboard/deploy.sh <ssh host>
# Run from the repo root on a clean checkout. The image is tagged with the commit SHA, sent with
# `docker save | ssh docker load` (no registry), started, checked, and rolled back on failure.
set -euo pipefail

host="${1:?usage: infra/keyboard/deploy.sh <ssh host>}"
domain="shala.alimberdi.tech"
remote="projects/shala-keyboard"

if [[ -n "$(git status --porcelain)" ]]; then
  echo "commit or stash your changes first" >&2
  exit 2
fi
sha="$(git rev-parse HEAD)"
image="shala-qazaq-keyboard:$sha"

uv run --project packages/qazaq_nlp python apps/playground/build_public_bundle.py \
  --shared --allow-host "$domain" --out dist/keyboard-server
docker build --quiet -t "$image" dist/keyboard-server
docker save "$image" | gzip | ssh "$host" 'gunzip | docker load --quiet'

ssh "$host" "mkdir -p $remote"
scp -q infra/keyboard/docker-compose.yml "$host:$remote/docker-compose.yaml"
ssh "$host" "bash -s" "$sha" "$remote" <<'REMOTE'
set -euo pipefail
sha="$1"; cd "$2"
touch .env
prev="$(grep -E '^KEYBOARD_TAG=' .env | cut -d= -f2 || true)"
grep -q '^KEYBOARD_TAG=' .env || echo "KEYBOARD_TAG=" >> .env
sed -i "s/^KEYBOARD_TAG=.*/KEYBOARD_TAG=$sha/" .env
docker compose up -d --remove-orphans
for _ in $(seq 1 60); do
  if curl -fsS --max-time 2 -H "Host: shala.alimberdi.tech" http://127.0.0.1:8085/api/health; then
    echo; echo "deployed $sha"
    exit 0
  fi
  sleep 3
done
echo "health check failed, rolling back to ${prev:-none}" >&2
if [[ -n "$prev" ]]; then
  sed -i "s/^KEYBOARD_TAG=.*/KEYBOARD_TAG=$prev/" .env
  docker compose up -d --remove-orphans
fi
exit 1
REMOTE
