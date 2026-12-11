#!/usr/bin/env bash
# Deploy a given commit SHA on the server:  ./deploy.sh <40-char sha>
# Pulls images from GHCR, restarts only this project, checks health,
# and rolls back to the previous tag if the health check fails.
set -euo pipefail
cd "$(dirname "$0")"

sha="${1:-}"
if [[ ! "$sha" =~ ^[0-9a-f]{40}$ ]]; then
  echo "usage: $0 <40-char commit sha>" >&2
  exit 2
fi

prev="$(grep -E '^SURVEY_TAG=' .env | cut -d= -f2 || true)"
sed -i "s/^SURVEY_TAG=.*/SURVEY_TAG=$sha/" .env

docker compose pull --quiet
docker compose up -d --remove-orphans

for _ in $(seq 1 30); do
  if curl -fsS --max-time 2 http://127.0.0.1:8084/api/health >/dev/null; then
    echo "deployed $sha"
    exit 0
  fi
  sleep 2
done

echo "health check failed, rolling back to ${prev:-none}" >&2
if [[ -n "$prev" ]]; then
  sed -i "s/^SURVEY_TAG=.*/SURVEY_TAG=$prev/" .env
  docker compose up -d --remove-orphans
fi
exit 1
