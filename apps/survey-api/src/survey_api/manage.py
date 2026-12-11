"""Admin commands. They run with the owner connection string from your
local .env (written by `neon init`), never inside the public API container.

    uv run survey-manage setup-db      migrations + API role + grants + prompts
    uv run survey-manage migrate
    uv run survey-manage sync-prompts
    uv run survey-manage api-dsn       print the restricted DSN for the API
    uv run survey-manage stats
    uv run survey-manage export --out ../../data/processed
    uv run survey-manage replay-spool path/to/responses.jsonl
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import psycopg
from psycopg import sql

API_ROLE = "survey_api"
BACKUP_ROLE = "survey_backup"
MIGRATION_LOCK = 7_482_210_355


def _db_dir() -> Path:
    env = os.environ.get("SURVEY_DB_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[4] / "db"


def _load_dotenv() -> None:
    """Minimal .env reader. Existing env vars win, then the first file that sets a key.
    `.env.local` is written by `neon init` / `neon env pull`; `.env` holds our own secrets."""
    root = _db_dir().parent
    for path in (root / ".env.local", root / ".env", Path.cwd() / ".env"):
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip().removeprefix("export ").strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


def _admin_dsn() -> str:
    for name in ("SURVEY_ADMIN_DATABASE_URL", "DATABASE_URL_UNPOOLED", "DATABASE_URL"):
        value = os.environ.get(name)
        if value:
            return value
    sys.exit("No admin connection string. Run `neon init` or set SURVEY_ADMIN_DATABASE_URL.")


def _connect() -> psycopg.Connection:
    return psycopg.connect(_admin_dsn(), autocommit=False, prepare_threshold=None)


def migrate(conn: psycopg.Connection) -> list[str]:
    applied_now: list[str] = []
    with conn.cursor() as cur:
        cur.execute("select pg_advisory_xact_lock(%s)", (MIGRATION_LOCK,))
        cur.execute(
            """create table if not exists public.schema_migrations (
                   name text primary key,
                   sha256 text not null,
                   applied_at timestamptz not null default now())"""
        )
        cur.execute("select name, sha256 from public.schema_migrations")
        applied = dict(cur.fetchall())
        for path in sorted((_db_dir() / "migrations").glob("*.sql")):
            body = path.read_text(encoding="utf-8")
            digest = hashlib.sha256(body.encode()).hexdigest()
            if path.name in applied:
                if applied[path.name] != digest:
                    raise SystemExit(
                        f"{path.name} changed after it was applied. "
                        "Migrations are immutable: add a new file instead."
                    )
                continue
            cur.execute(body)
            cur.execute(
                "insert into public.schema_migrations (name, sha256) values (%s, %s)",
                (path.name, digest),
            )
            applied_now.append(path.name)
    conn.commit()
    return applied_now


def ensure_api_role(conn: psycopg.Connection, password: str) -> None:
    if len(password) < 24:
        raise SystemExit("SURVEY_API_DB_PASSWORD must be at least 24 characters.")
    with conn.cursor() as cur:
        cur.execute("select 1 from pg_roles where rolname = %s", (API_ROLE,))
        if cur.fetchone() is None:
            statement = sql.SQL(
                "create role {} with login nosuperuser nocreatedb nocreaterole noinherit "
                "noreplication connection limit 20 password {}"
            )
        else:
            # Non-superusers (like Neon's owner role) may only touch these attributes.
            statement = sql.SQL("alter role {} with login connection limit 20 password {}")
        cur.execute(statement.format(sql.Identifier(API_ROLE), sql.Literal(password)))
        cur.execute((_db_dir() / "grants.sql").read_text(encoding="utf-8"))
    conn.commit()


def ensure_backup_role(conn: psycopg.Connection, password: str) -> None:
    """Read-only role for the nightly pg_dump on the server (infra/backup.sh)."""
    if len(password) < 24:
        raise SystemExit("SURVEY_BACKUP_DB_PASSWORD must be at least 24 characters.")
    with conn.cursor() as cur:
        cur.execute("select 1 from pg_roles where rolname = %s", (BACKUP_ROLE,))
        if cur.fetchone() is None:
            statement = sql.SQL(
                "create role {} with login nosuperuser nocreatedb nocreaterole noinherit "
                "noreplication connection limit 2 password {}"
            )
        else:
            statement = sql.SQL("alter role {} with login connection limit 2 password {}")
        cur.execute(statement.format(sql.Identifier(BACKUP_ROLE), sql.Literal(password)))
        cur.execute("grant usage on schema survey to survey_backup")
        cur.execute("grant select on all tables in schema survey to survey_backup")
        cur.execute("grant select on all sequences in schema survey to survey_backup")
        cur.execute(
            "alter default privileges in schema survey grant select on tables to survey_backup"
        )
        cur.execute(
            "alter default privileges in schema survey grant select on sequences to survey_backup"
        )
    conn.commit()


def replay_spool(conn: psycopg.Connection, path: Path) -> None:
    ok = skipped = 0
    with conn.cursor() as cur:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            try:
                cur.execute("savepoint replay")
                cur.execute(
                    "select api.submit_response(%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        r["session_id"],
                        r["prompt_id"],
                        r["text"],
                        r["text_hash"],
                        r["ms_elapsed"],
                        r["keystrokes"],
                        r["pasted"],
                        r["status"],
                        [*r["flags"], "spooled"],
                    ),
                )
                cur.execute("release savepoint replay")
                ok += 1
            except psycopg.Error as exc:
                cur.execute("rollback to savepoint replay")
                skipped += 1
                print(f"skipped one record: {exc.sqlstate}")
    conn.commit()
    print(f"replayed {ok}, skipped {skipped}. Delete the spool file once you've checked this.")


def sync_prompts(conn: psycopg.Connection) -> tuple[int, int]:
    path = _db_dir() / "prompts.csv"
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    keys = [r["key"].strip() for r in rows]
    if len(keys) != len(set(keys)):
        raise SystemExit("prompts.csv has duplicate keys")
    with conn.cursor() as cur:
        for r in rows:
            target = (r.get("target") or "").strip() or None
            cur.execute(
                """insert into survey.prompts (key, kind, text_kk, text_ru, target, active)
                   values (%s, %s, %s, %s, %s, true)
                   on conflict (key) do update set
                       kind = excluded.kind, text_kk = excluded.text_kk,
                       text_ru = excluded.text_ru, target = excluded.target,
                       active = true, updated_at = now()""",
                (
                    r["key"].strip(),
                    r["kind"].strip(),
                    r["text_kk"].strip(),
                    r["text_ru"].strip(),
                    target,
                ),
            )
        cur.execute(
            "update survey.prompts set active = false, updated_at = now() "
            "where active and not (key = any(%s))",
            (keys,),
        )
        deactivated = cur.rowcount
    conn.commit()
    return len(rows), deactivated


def api_dsn() -> str:
    password = os.environ.get("SURVEY_API_DB_PASSWORD")
    if not password:
        raise SystemExit("Set SURVEY_API_DB_PASSWORD first.")
    base = os.environ.get("DATABASE_URL") or _admin_dsn()  # pooled host if available
    parts = urlsplit(base)
    host = parts.hostname or ""
    port = f":{parts.port}" if parts.port else ""
    netloc = f"{API_ROLE}:{quote(password, safe='')}@{host}{port}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, ""))


def stats(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "select count(*), count(*) filter (where status = 'suspect') from survey.sessions"
        )
        s_total, s_suspect = cur.fetchone()  # type: ignore[misc]
        cur.execute(
            """select p.kind, r.status, count(*) from survey.responses r
               join survey.prompts p on p.id = r.prompt_id
               group by 1, 2 order by 1, 2"""
        )
        print(f"sessions: {s_total} (suspect {s_suspect})")
        for kind, status, n in cur.fetchall():
            print(f"responses {kind:8} {status:8} {n}")
        cur.execute(
            """select f, count(*) from survey.responses, unnest(flags) f
               group by f order by 2 desc"""
        )
        for flag, n in cur.fetchall():
            print(f"flag {flag:18} {n}")


def export(conn: psycopg.Connection, out: Path, include_suspect: bool) -> None:
    out.mkdir(parents=True, exist_ok=True)
    query = """
        select r.id, r.session_id, s.device_hash, r.created_at, p.key, p.kind, p.target,
               r.text, r.status, r.flags, s.kk_layout, s.platform
        from survey.responses r
        join survey.sessions s on s.id = r.session_id
        join survey.prompts p on p.id = r.prompt_id
        left join lateral (
            select decision from survey.reviews v
            where v.response_id = r.id order by v.created_at desc limit 1
        ) d on true
        where coalesce(d.decision, case when r.status = 'ok' then 'keep' else 'drop' end) = 'keep'
           or %s
        order by r.created_at
    """
    with conn.cursor() as cur:
        cur.execute(query, (include_suspect,))
        rows = cur.fetchall()

    corpus = out / "survey_corpus.csv"
    pairs = out / "survey_rewrite_pairs.csv"
    with (
        corpus.open("w", encoding="utf-8", newline="") as fc,
        pairs.open("w", encoding="utf-8", newline="") as fp,
    ):
        wc, wp = csv.writer(fc), csv.writer(fp)
        wc.writerow(
            [
                "source",
                "user_id",
                "chat_id",
                "message_id",
                "date",
                "text",
                "prompt_key",
                "kind",
                "status",
                "flags",
                "kk_layout",
                "platform",
            ]
        )
        wp.writerow(["typed", "correct", "prompt_key", "user_id", "kk_layout", "platform"])
        for (
            rid,
            sid,
            dev,
            created,
            key,
            kind,
            target,
            text,
            status,
            flags,
            layout,
            platform,
        ) in rows:
            user_id = dev[:16]
            wc.writerow(
                [
                    "survey",
                    user_id,
                    f"survey:{sid}",
                    rid,
                    created.isoformat(),
                    text,
                    key,
                    kind,
                    status,
                    "|".join(flags),
                    layout,
                    platform,
                ]
            )
            if kind == "rewrite":
                wp.writerow([text, target, key, user_id, layout, platform])
    print(f"wrote {len(rows)} rows to {corpus} and rewrite pairs to {pairs}")


def main() -> None:
    _load_dotenv()
    parser = argparse.ArgumentParser(prog="survey-manage")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup-db")
    sub.add_parser("migrate")
    sub.add_parser("sync-prompts")
    sub.add_parser("api-dsn")
    sub.add_parser("stats")
    exp = sub.add_parser("export")
    exp.add_argument("--out", type=Path, required=True)
    exp.add_argument("--include-suspect", action="store_true")
    rep = sub.add_parser("replay-spool")
    rep.add_argument("path", type=Path)
    args = parser.parse_args()

    if args.cmd == "api-dsn":
        print(api_dsn())
        return

    with _connect() as conn:
        if args.cmd in {"setup-db", "migrate"}:
            done = migrate(conn)
            print("applied:", ", ".join(done) if done else "nothing new")
        if args.cmd == "setup-db":
            password = os.environ.get("SURVEY_API_DB_PASSWORD")
            if not password:
                raise SystemExit("Set SURVEY_API_DB_PASSWORD (see README).")
            ensure_api_role(conn, password)
            print(f"role {API_ROLE}: ready, grants applied")
            backup_password = os.environ.get("SURVEY_BACKUP_DB_PASSWORD")
            if backup_password:
                ensure_backup_role(conn, backup_password)
                print(f"role {BACKUP_ROLE}: ready (read-only)")
        if args.cmd in {"setup-db", "sync-prompts"}:
            total, off = sync_prompts(conn)
            print(f"prompts: {total} active, {off} deactivated")
        if args.cmd == "stats":
            stats(conn)
        if args.cmd == "export":
            export(conn, args.out, args.include_suspect)
        if args.cmd == "replay-spool":
            replay_spool(conn, args.path)


if __name__ == "__main__":
    main()
