# shala-qazaq

Autocorrect and next-word prediction for mixed Kazakh-Russian chat text, the way people actually type it:

```
калай      → қалай
менин      → менің
крч        → короче
бзр жок    → базар жоқ
```

A student project for the SDU NLP course (INF 376) by a team of three. The core is classic NLP: n-gram language models, a noisy-channel spellchecker with weighted edit distance, and char n-gram TF-IDF for candidate search.

## What is here now

The first piece is the **data collection survey** at `survey.alimberdi.tech`. A visitor agrees to the data terms, answers two short tasks, and leaves:

- **explain**: write a few sentences on a topic, the way you'd write in a chat (free text for the corpus)
- **rewrite**: retype a correct Kazakh message the way you'd type it to a friend (gives `typed → correct` pairs for evaluating autocorrect)

```
browser ──HTTPS──> Caddy (static site + /api proxy, CSP, headers)
                     │
                     └──> FastAPI (restricted DB role, Turnstile, anti-spam)
                             │
                             └──> Neon Postgres (api.* functions only)
```

Details: [architecture](docs/architecture.md), [security](docs/security.md), [deployment](docs/deployment.md), [data collection](docs/data-collection.md), [final project](docs/final-project.md), [data](docs/data.md), [git workflow](docs/git-workflow.md), [decisions](docs/decisions.md).

## Repository layout

```
apps/survey-api/   FastAPI backend, admin CLI (survey-manage), tests
apps/survey-web/   survey UI (Vite, React, TypeScript)
db/                migrations, grants, prompts.csv
infra/             docker compose, Caddyfile, backups
docs/              project documentation
```

## Getting started

You need: Node 22, [uv](https://docs.astral.sh/uv/), Git. Docker for running the full stack.

### 1. Connect the Neon database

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

### 2. Create the schema, the API role and the prompts

```bash
cd apps/survey-api
uv sync
uv run survey-manage setup-db
uv run survey-manage api-dsn        # prints the DSN the API container uses
```

`setup-db` is safe to re-run. It applies new migrations, (re)sets the `survey_api` role password, applies grants and syncs `db/prompts.csv`.

### 3. Run locally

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

### 4. Tests

```bash
cd apps/survey-api
TEST_ADMIN_DATABASE_URL=postgresql://owner:pw@localhost:5432/survey_test uv run pytest
```

The tests drop and recreate the survey schema. Point them at a throwaway local Postgres, never at Neon.

## Working on the survey

- Add or edit tasks in `db/prompts.csv`, then `uv run survey-manage sync-prompts`. Removed rows are deactivated, not deleted.
- Check progress: `uv run survey-manage stats`.
- Export clean data: `uv run survey-manage export --out ../../data/processed`.

## Team

- Adilkhan: all code
- Teammates: data collection and labelling (see [data collection](docs/data-collection.md))

## License

Private repository, all rights reserved. Third-party skills in `.claude/skills/` keep their own Apache-2.0 license.
