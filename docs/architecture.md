# Architecture

## Survey

```
                  survey.alimberdi.tech
browser ──HTTPS──> reverse proxy on the server (or Caddy itself, edge mode)
                     │
                     ▼
               web container: Caddy
               - serves the built React app from /srv
               - security headers, CSP, 16 KB body limit
               - /api/* ──> api:8000, sets X-Real-IP
                     │
                     ▼
               api container: FastAPI + uvicorn (non-root, read-only fs)
               - Turnstile check on session start
               - HMAC session tokens, in-memory rate limit
               - anti-spam analysis, silent "suspect" marking
               - spool file if the database is unreachable
                     │  role survey_api: EXECUTE on api.* only
                     ▼
               Neon Postgres
               - schema survey: prompts, sessions, assignments, responses, reviews
               - schema api: SECURITY DEFINER functions with durable limits
```

### Request flow

1. `GET /api/config` returns the Turnstile site key, consent version and text limits.
2. The visitor ticks consent, answers the keyboard question and passes Turnstile.
3. `POST /api/sessions` verifies Turnstile, creates a session through `api.start_session` and assigns one `explain` and one `rewrite` prompt through `api.assign_prompt`. The response carries an HMAC session token (3 h) and the two prompts.
4. `POST /api/responses` (Bearer token) checks the prompt was assigned to this session, cleans the text, applies visible rules (word count, length), runs anti-spam analysis and calls `api.submit_response`.
5. `POST /api/sessions/next` hands out up to 5 extra prompts.

### Why SQL functions

The API role cannot read or change tables. It can only call four functions. If the API container were compromised, an attacker could still only create sessions and insert answers within the same limits a browser has. Rate limits that must survive restarts (per device, per IP) live in those functions.

### Prompt assignment

Prompts are picked least-answered first, then at random, skipping prompts the same device has already seen. This spreads answers evenly over the pool so the corpus is not 80% one topic.

### Admin path

Admin work runs from a laptop with the owner DSN in the root `.env`:

```
survey-manage setup-db      migrations, survey_api role, grants, prompts
survey-manage stats         counts by status and flag
survey-manage export        clean CSVs into data/processed
survey-manage replay-spool  import answers spooled during a DB outage
```

## NLP package (next)

Planned: `shala/` Python package with tokenizer, chat-grouped split, n-gram counts, spellchecker, completion trie and evaluation. The browser extension will load an exported `model.json` and run fully offline.
