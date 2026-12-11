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

```bash
cp infra/.env.backup.example infra/.env.backup && chmod 600 infra/.env.backup
# BACKUP_DATABASE_URL = DSN for role survey_backup on the unpooled host
sudo crontab -u deploy -e
# 15 3 * * *  /opt/shala-qazaq/infra/backup.sh >> /opt/shala-qazaq/backup.log 2>&1
```

Copy a dump off the server now and then (laptop or Drive). Test a restore once:

```bash
pg_restore --list survey-YYYYMMDD.dump | head
```

### Spool

If Neon is unreachable when someone submits, the answer goes to the `api_spool` volume. Check and replay:

```bash
docker compose exec api ls -l /spool
docker compose cp api:/spool/responses.jsonl ./responses.jsonl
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
