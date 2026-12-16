# Survey: running it locally

The data collection survey at https://survey.alimberdi.tech: a visitor agrees to the data terms,
answers two short tasks (free text in chat style, and retyping a correct Kazakh message the way
they would type it to a friend) and leaves.

```
browser ──HTTPS──> Caddy (static site + /api proxy, CSP, headers)
                     │
                     └──> FastAPI (restricted DB role, Turnstile, anti-spam)
                             │
                             └──> Neon Postgres (api.* functions only)
```

More: [architecture](architecture.md), [security](security.md), [deployment](deployment.md),
[data collection](data-collection.md).

You need: Node 22, [uv](https://docs.astral.sh/uv/), Git. Docker for running the full stack.

## 1. Connect the Neon database

The repo is already linked to the Neon project (`.neon`, `neon.ts`). On your own machine, in the repo root:

```bash
npm i -g neon@latest
neon login
neon env pull          # writes .env.local with the owner connection strings
```

`.env.local` is gitignored and Neon overwrites it on every pull. Do not paste its contents anywhere.

Our own secret goes into `.env` (also gitignored):

```bash
python -c "import secrets; print('SURVEY_API_DB_PASSWORD=' + secrets.token_urlsafe(32))" >> .env
```

## 2. Create the schema, the API role and the prompts

```bash
cd apps/survey-api
uv sync
uv run survey-manage setup-db
uv run survey-manage api-dsn        # prints the DSN the API container uses
```

`setup-db` is safe to re-run. It applies new migrations, (re)sets the `survey_api` role password, applies grants and syncs `db/prompts.csv`.

## 3. Run locally

```bash
# terminal 1
cd apps/survey-api
cp .env.dev.example .env.dev        # fill SURVEY_DATABASE_URL (use a dev branch)
uv run --env-file .env.dev uvicorn survey_api.asgi:app --reload --port 8000

# terminal 2
cd apps/survey-web
npm ci
npm run dev                          # http://localhost:5173
```

Local development uses Cloudflare's always-pass Turnstile test keys.

## 4. Tests

```bash
cd apps/survey-api
TEST_ADMIN_DATABASE_URL=postgresql://owner:pw@localhost:5432/survey_test uv run pytest
```

The tests drop and recreate the survey schema. Point them at a throwaway local Postgres, never at Neon.

## Working on the survey

- Add or edit tasks in `db/prompts.csv`, then `uv run survey-manage sync-prompts`. Removed rows are deactivated, not deleted.
- Check progress: `uv run survey-manage stats`.
- Export clean data: `uv run survey-manage export --out ../../data/processed`.

