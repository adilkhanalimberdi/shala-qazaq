# Deployment

## Production today

| | |
|---|---|
| URL | https://survey.alimberdi.tech (DNS proxied by Cloudflare) |
| Server | shared AWS EC2 host, project dir `~/projects/shala-qazaq` |
| Containers | `shala_survey_web` (Caddy, `127.0.0.1:8084`), `shala_survey_api` |
| TLS | host nginx + Let's Encrypt (webroot), config in `infra/nginx/` |
| Real client IP | nginx `cloudflare-realip.conf` → `X-Forwarded-For` → Caddy → `X-Real-IP` |
| Database | Neon, branch `production`, API uses role `survey_api` |
| Images | `ghcr.io/adilkhanalimberdi/shala-qazaq/survey-{api,web}:<sha>` |

Release flow:

1. Push to `main` → `ci` → on success `release` builds and pushes both images (sha + `latest`).
2. On the server: `cd ~/projects/shala-qazaq && ./deploy.sh <full sha>`.
   It pins `SURVEY_TAG` in `.env`, pulls, restarts only this project, checks `/api/health` and rolls back on failure.

Nothing is built on the server. Server files: `docker-compose.yaml` (= `infra/docker-compose.prod.yml`), `.env` (tag), `.env.api` (secrets, 600), `deploy.sh`.

Automatic deploy from Actions needs three repo secrets (`DEPLOY_SSH_KEY`, `DEPLOY_HOST`, `DEPLOY_KNOWN_HOSTS`); until they exist, run `deploy.sh` by hand.

### Keyboard (shala.alimberdi.tech)

| | |
|---|---|
| URL | https://shala.alimberdi.tech (DNS proxied by Cloudflare) |
| Server | same host, project dir `~/projects/shala-keyboard` |
| Container | `shala_keyboard` (`127.0.0.1:8085`), `mem_limit 1200m`, read-only, about 0.9 GB used |
| Model | the shared model (`research/share`): the chats' common language only, no messages |
| TLS | host nginx + Let's Encrypt (webroot), config `infra/nginx/shala.alimberdi.tech`, no access log |
| Image | `shala-qazaq-keyboard:<sha>`, local only (no registry) |

The image holds a model built from the local `data/` folder, which CI never sees. So it is built
on the team's computer and loaded over SSH:

```bash
infra/keyboard/deploy.sh ec2-13-50-93-241.eu-north-1.compute.amazonaws.com
```

It needs a clean checkout, builds `dist/keyboard-server`, sends the image with
`docker save | ssh docker load`, pins `KEYBOARD_TAG` in the server's `.env`, restarts the
container, checks `/api/health` and rolls back on failure. Nothing is built on the server.

Hugging Face Spaces was the first plan, but since December 2026 a Docker Space on free hardware
needs a PRO subscription, and the host has room once the model loads its counts compactly.

---

The rest of this file describes the general setup options.

Target: `survey.alimberdi.tech` on our own server, Docker Compose, database on Neon.

## One-time setup

### Neon

1. `neon env pull` in the repo root (see README). This writes the owner DSN to `.env.local` on your laptop.
2. Generate and add `SURVEY_API_DB_PASSWORD` (and `SURVEY_BACKUP_DB_PASSWORD` if you want backups) to `.env`.
3. `cd apps/survey-api && uv run survey-manage setup-db`
4. `uv run survey-manage api-dsn` → this goes into `infra/.env.api` on the server as `SURVEY_DATABASE_URL`.

Production uses the Neon branch `production`. For experiments run `neon checkout dev --create` (it repoints `.env.local` at the dev branch) and `neon checkout production` to switch back. Check which branch `.env.local` points to before running `setup-db`.

### Cloudflare Turnstile

Cloudflare dashboard → Turnstile → Add widget:
- hostname: `survey.alimberdi.tech`
- mode: Managed

Put the site key and secret into `infra/.env.api`.

### Server

```bash
sudo adduser --system --group --home /opt/shala-qazaq deploy
sudo usermod -aG docker deploy
sudo -u deploy git clone git@github.com:adilkhanalimberdi/shala-qazaq.git /opt/shala-qazaq
cd /opt/shala-qazaq/infra
cp .env.api.example .env.api && chmod 600 .env.api   # fill it in
```

Two ways to expose the site.

**A. The server already runs nginx/Caddy/Traefik on 80/443 (default).** The web container listens on `127.0.0.1:8081`. Point the existing proxy at it, for example nginx:

```nginx
server {
    server_name survey.alimberdi.tech;
    listen 443 ssl http2;
    # ssl_certificate ... (certbot)
    client_max_body_size 16k;
    location / {
        proxy_pass http://127.0.0.1:8081;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;   # overwrite, do not append
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

**B. Nothing else uses 80/443.** Caddy gets the certificate itself:

```bash
docker compose -f docker-compose.yml -f docker-compose.edge.yml up -d --build
```

Start (mode A):

```bash
docker compose up -d --build
docker compose ps
curl -s http://127.0.0.1:8081/api/health
```

If Cloudflare proxying (orange cloud) is turned on later, add Cloudflare's IP ranges to `trusted_proxies` in the Caddyfile, or client IPs will all look the same.

### Backups

Three layers, so answers survive a mistake, a Neon problem or a server loss:

1. **Neon history.** Neon keeps a short point-in-time history of the `production` branch, so a bad change can be undone from the console (Branches, Restore).
2. **Encrypted dumps every 6 hours.** `shala-qazaq-backup.timer` on the server runs `infra/backup/shala-qazaq-backup.sh`:
   `pg_dump` of schema `survey` with the read-only `survey_backup` role, encrypted with `age` to the same recipients as the pp backups, kept 7 days locally in `~/backups/shala-qazaq/` and copied to Backblaze B2 (`pp-backups-7-4/shala-qazaq/daily`, plus `monthly` on the 1st).
   The age private key is not on the server, so a stolen server disk does not expose answers.
3. **Spool.** If Neon is down when someone submits, the answer is written to the `survey_spool` volume and replayed later (below).

Check backups:

```bash
systemctl list-timers shala-qazaq-backup.timer
journalctl -u shala-qazaq-backup.service -n 20
ls -lh ~/backups/shala-qazaq/
rclone ls b2:pp-backups-7-4/shala-qazaq/daily | tail
```

Restore (on your laptop, where the age key is):

```bash
age -d -i key.txt survey_YYYY-MM-DDTHHMMZ.dump.age > survey.dump
pg_restore --list survey.dump | head          # check
pg_restore --no-owner --data-only --schema=survey -d "$TARGET_DSN" survey.dump
```

Restore into a fresh Neon branch first, check it, then switch the API's DSN.

### Spool

If Neon is unreachable when someone submits, the answer goes to the `api_spool` volume. Check and replay:

```bash
docker compose exec survey-api ls -l /spool
docker compose cp survey-api:/spool/responses.jsonl ./responses.jsonl
# on your laptop, with the owner .env:
uv run survey-manage replay-spool responses.jsonl
```

## Monitoring

UptimeRobot (free): HTTP monitor on `https://survey.alimberdi.tech/api/health`, every 5 minutes, alert to Telegram or email.

`/api/health` does not touch the database on purpose. Neon's free plan suspends idle compute and wakes it on the next query in well under a second, which is fine for a survey. Pinging the database every few minutes would keep compute running around the clock and can use up the plan's monthly compute hours. Check the current limit in the Neon console before changing this.

## CI/CD

Now: `ci.yml` runs on every push and PR (gitleaks, lint, tests with Postgres, audits, Caddyfile validation, image builds).

Next, once server access is set up:

1. `deploy.yml` on push to `main`, after CI passes, in a GitHub Environment `production` with required reviewer (you).
2. Build both images, push to GHCR tagged with the commit SHA.
3. SSH to the server as `deploy` with a key restricted in `authorized_keys`:
   `command="/opt/shala-qazaq/infra/deploy.sh",no-port-forwarding,no-agent-forwarding,no-pty ssh-ed25519 ...`
4. `deploy.sh` pulls the given SHA tags and runs `docker compose up -d`. It accepts only a 40-char hex SHA as input.
5. Secrets (`SSH_KEY`, `SSH_HOST`, `SSH_KNOWN_HOSTS`) live only in the `production` environment. Pin the host key; never use `StrictHostKeyChecking=no`.

Also turn on in GitHub settings: branch protection for `main` (PR + green CI), Dependabot alerts, secret scanning if available.
