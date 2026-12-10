#!/usr/bin/env bash
# Nightly read-only dump of the survey schema. Runs on the server from cron:
#   15 3 * * *  /opt/shala-qazaq/infra/backup.sh >> /var/log/survey-backup.log 2>&1
# Needs infra/.env.backup (chmod 600) with BACKUP_DATABASE_URL for the
# survey_backup role (read-only, created by `survey-manage setup-db`).
set -euo pipefail
umask 077

here="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$here/.env.backup"
dest="${BACKUP_DIR:-/var/backups/survey}"
keep_days="${BACKUP_KEEP_DAYS:-14}"
mkdir -p "$dest"

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
docker run --rm --network host -e DATABASE_URL="$BACKUP_DATABASE_URL" postgres:17-alpine \
  sh -c 'pg_dump --format=custom --schema=survey --no-owner --no-privileges "$DATABASE_URL"' \
  > "$dest/survey-$stamp.dump"

find "$dest" -name 'survey-*.dump' -mtime +"$keep_days" -delete
echo "$(date -u +%FT%TZ) backup ok: survey-$stamp.dump"
