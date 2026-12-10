# Security

The survey link goes to friends who will try to break it. This is the threat model and what stops each attack.

## Threats and controls

| Threat | Control |
|---|---|
| SQL injection | Bound parameters only. The API role can only `EXECUTE` four `api.*` functions, so even a bug cannot read or delete tables. |
| XSS | React escapes all text. No `dangerouslySetInnerHTML`, no inline scripts. CSP: `script-src 'self' https://challenges.cloudflare.com`, `object-src 'none'`, `base-uri 'none'`. Answers are stored verbatim and must be escaped by whatever renders them later. |
| CSRF | No cookies at all. The session token travels in the `Authorization` header, and every POST must be `application/json`, which a cross-site form cannot send. No CORS headers are set. |
| SSRF | The API makes one outbound call to a fixed Cloudflare URL. Nothing is fetched from user input. `httpx` does not follow redirects and ignores proxy env vars. |
| Privilege escalation | `survey_api`: `NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT`, connection limit 20, `statement_timeout 5s`, no table grants, no `CREATE` on `public`. Functions are `SECURITY DEFINER` with a fixed `search_path`. Request models use `extra="forbid"`, so fields like `is_admin` are rejected. |
| Bots and scripts | Cloudflare Turnstile on session start, verified server-side with hostname and action checks. Fails closed. |
| Spam from one device | Per device: 10 sessions/h, 20 answers/h. Per IP: 300 sessions/h (campus NAT). In-process: 60 requests/min and 8 session starts/min per IP. |
| Junk text | Honeypot field, paste blocked in the UI, typing speed and keystroke checks, repeated characters, low word diversity, keyboard mashing (`йцукен`), symbol spam, copying the prompt, duplicate text. Junk is stored as `suspect` with flags, and the client gets the same `{"ok": true}`. Nobody learns which rule they tripped. |
| Session tampering | Tokens are HMAC-SHA256 over `session_id.issued_at`, checked with `compare_digest`, valid 3 h. Answers are accepted only for prompts assigned to that session. |
| Oversized requests | Caddy: 16 KB body limit. API: 8 KB `Content-Length` limit, text max 800 chars, field length limits. |
| Clickjacking | `frame-ancestors 'none'`, `X-Frame-Options: DENY`. |
| IP spoofing | `X-Real-IP` is set by Caddy from `{client_ip}`. Caddy trusts forwarding headers only from private ranges. The API ignores the header unless `SURVEY_TRUST_PROXY=1`, and its port is never published. |
| Leaked secrets | `.env*` gitignored, gitleaks in CI, owner DSN never on the server, test Turnstile keys rejected in prod, settings refuse short or equal secrets. |
| Container escape / pivot | Both containers: read-only root fs, `cap_drop: ALL`, `no-new-privileges`, memory and pid limits. API runs as uid 10001. |
| Supply chain | Exact dependency pins, lockfiles, `npm ci` with `ignore-scripts`, Actions pinned to commit SHAs, Dependabot with a 14-day cooldown, pip-audit and npm audit in CI. |
| Data loss | Neon point-in-time history, nightly `pg_dump` with a read-only role, spool file for answers that arrive during a DB outage. |

## Privacy

- Stored per session: consent version, UI language, keyboard answer, device type (mobile/desktop), HMAC of IP, HMAC of a random device id.
- Stored per answer: text, timing, keystroke count, flags.
- Not stored: IP, user agent, names, cookies. Uvicorn access logs are off, Caddy access logs are off.
- Raw answers are never published. Reports show aggregates and anonymised examples.

## Things to check by hand after deploy

1. Browser console on the live page: no CSP violations. If Turnstile reports a blocked inline style, add `'unsafe-inline'` to `style-src` only (not `script-src`).
2. `curl -sI https://survey.alimberdi.tech` shows HSTS, CSP, `X-Frame-Options`, no `Server` header.
3. `curl -s https://survey.alimberdi.tech/api/docs` returns 404.
4. From a phone on mobile data and from campus Wi-Fi: full flow works.

## Reporting

Found a problem? Message Adilkhan directly. Do not open a public issue.
