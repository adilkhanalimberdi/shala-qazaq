#!/usr/bin/env bash
# Survey DB backup: pg_dump (read-only role) -> age encryption -> local rotation + Backblaze B2.
# Server copy: /home/ubuntu/backups/shala-qazaq-backup.sh, run by shala-qazaq-backup.timer.
# Same layout as pp-backup.sh. The age private key is NOT on the server: decrypt on your laptop.
set -euo pipefail

BACKUP_DIR=/home/ubuntu/backups/shala-qazaq
ENV_FILE=/home/ubuntu/backups/shala-qazaq.env        # BACKUP_DATABASE_URL (survey_backup role)
RECIPIENTS=/home/ubuntu/backups/age-recipients.txt
REMOTE=b2:pp-backups-7-4/shala-qazaq
LOCAL_KEEP_DAYS=7
PG_IMAGE=postgres:18-alpine                          # must match Neon's major version

umask 077
mkdir -p "$BACKUP_DIR"
find "$BACKUP_DIR" -name '*.part' -delete

file="survey_$(date -u +%Y-%m-%dT%H%MZ).dump.age"

# The DSN reaches pg_dump through --env-file, never through the command line.
docker run --rm --network host --env-file "$ENV_FILE" "$PG_IMAGE" \
  sh -c 'pg_dump --format=custom --schema=survey --no-owner --no-privileges "$BACKUP_DATABASE_URL"' \
  | age -R "$RECIPIENTS" > "$BACKUP_DIR/$file.part"

# A custom-format dump is never this small; catch empty output from a failed pg_dump.
if [ "$(stat -c%s "$BACKUP_DIR/$file.part")" -lt 1024 ]; then
  echo "backup too small, aborting" >&2
  exit 1
fi
mv "$BACKUP_DIR/$file.part" "$BACKUP_DIR/$file"

rclone copyto "$BACKUP_DIR/$file" "$REMOTE/daily/$file"
if [ "$(date -u +%d%H)" = "0100" ]; then
  rclone copyto "$BACKUP_DIR/$file" "$REMOTE/monthly/$file"
fi

find "$BACKUP_DIR" -name 'survey_*.dump.age' -mtime +"$LOCAL_KEEP_DAYS" -delete
echo "ok: $file ($(stat -c%s "$BACKUP_DIR/$file") bytes)"
