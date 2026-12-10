from __future__ import annotations

import httpx
import psycopg
import pytest

from .conftest import ADMIN_URL, FakeVerifier, needs_db, start_body

pytestmark = needs_db

REWRITE = "калайсын ертен сабакка барасын ба"

HONEST = (
    "сәлем крч ертең универге барамын ба білмеймін, автобус өте баяу жүреді сондықтан кешігемін"
)


async def start(client: httpx.AsyncClient, **overrides: object) -> tuple[dict[str, str], list]:
    resp = await client.post("/api/sessions", json=start_body(**overrides))
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['session_token']}"}, data["prompts"]


def answer(prompt: dict, text: str | None = None, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "prompt_id": prompt["id"],
        "text": text or (HONEST if prompt["kind"] == "explain" else REWRITE),
        "ms_elapsed": 45_000,
        "keystrokes": 120,
        "pasted": False,
    }
    body.update(overrides)
    return body


def latest_response() -> tuple[str, list[str], str]:
    with psycopg.connect(ADMIN_URL) as conn:
        row = conn.execute(
            "select status, flags, text from survey.responses order by id desc limit 1"
        ).fetchone()
    assert row is not None
    return row[0], list(row[1]), row[2]


async def test_health_and_config(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/health")).json() == {"ok": True}
    cfg = (await client.get("/api/config")).json()
    assert cfg["consent_version"] == "test-v1"
    assert "explain" in cfg["limits"]


async def test_full_flow(client: httpx.AsyncClient) -> None:
    auth, prompts = await start(client)
    assert [p["kind"] for p in prompts] == ["explain", "rewrite"]
    assert prompts[1]["target"]
    for p in prompts:
        resp = await client.post("/api/responses", json=answer(p), headers=auth)
        assert resp.status_code == 200, resp.text
    status, flags, _ = latest_response()
    assert status == "ok", flags

    again = await client.post("/api/responses", json=answer(prompts[0]), headers=auth)
    assert again.status_code == 409

    nxt = await client.post("/api/sessions/next", json={"kind": "explain"}, headers=auth)
    assert nxt.status_code == 200
    assert nxt.json()["prompt"]["id"] not in {p["id"] for p in prompts}


async def test_requires_consent_and_turnstile(
    client: httpx.AsyncClient, verifier: FakeVerifier
) -> None:
    resp = await client.post("/api/sessions", json=start_body(consent=False))
    assert resp.status_code == 422
    verifier.ok = False
    resp = await client.post("/api/sessions", json=start_body())
    assert resp.status_code == 403
    assert resp.json() == {"error": "turnstile_failed"}


async def test_rejects_unknown_fields_and_bad_types(client: httpx.AsyncClient) -> None:
    resp = await client.post("/api/sessions", json=start_body(is_admin=True))
    assert resp.status_code == 400
    resp = await client.post("/api/sessions", json=start_body(device_id="'; drop table x;--"))
    assert resp.status_code == 400
    assert "drop" not in resp.text


async def test_rejects_non_json_and_big_bodies(client: httpx.AsyncClient) -> None:
    resp = await client.post(
        "/api/sessions",
        content=b"a=b",
        headers={"content-type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 415
    resp = await client.post(
        "/api/responses",
        content=b"{" + b" " * 9000 + b"}",
        headers={"content-type": "application/json"},
    )
    assert resp.status_code == 413


async def test_token_is_required_and_bound(client: httpx.AsyncClient) -> None:
    _, prompts = await start(client)
    resp = await client.post("/api/responses", json=answer(prompts[0]))
    assert resp.status_code == 401
    other_auth, other_prompts = await start(client)
    foreign = [p for p in prompts if p["id"] not in {o["id"] for o in other_prompts}]
    if not foreign:
        pytest.skip("both sessions got the same prompts")
    # A prompt assigned to someone else's session is not answerable.
    resp = await client.post("/api/responses", json=answer(foreign[0]), headers=other_auth)
    assert resp.status_code == 400


async def test_visible_rules(client: httpx.AsyncClient) -> None:
    auth, prompts = await start(client)
    resp = await client.post("/api/responses", json=answer(prompts[0], "тым қысқа"), headers=auth)
    assert resp.json() == {"error": "too_short"}


async def test_junk_is_accepted_silently_but_flagged(client: httpx.AsyncClient) -> None:
    auth, prompts = await start(client)
    junk = "йцукенгшщз фывапролдж йцукенгшщз фывапролдж ячсмить йцукен фыва пролд жэ ячс"
    resp = await client.post("/api/responses", json=answer(prompts[0], junk), headers=auth)
    assert resp.json() == {"ok": True}
    status, flags, _ = latest_response()
    assert status == "suspect" and "keyboard_mash" in flags


async def test_honeypot_session_is_silently_suspect(client: httpx.AsyncClient) -> None:
    auth, prompts = await start(client, website="http://spam.example")
    resp = await client.post("/api/responses", json=answer(prompts[0]), headers=auth)
    assert resp.json() == {"ok": True}
    status, flags, _ = latest_response()
    assert status == "suspect" and "session_suspect" in flags


async def test_duplicate_text_from_same_device(client: httpx.AsyncClient) -> None:
    device = "11111111-2222-4333-8444-555555555555"
    auth1, p1 = await start(client, device_id=device)
    await client.post("/api/responses", json=answer(p1[0]), headers=auth1)
    auth2, p2 = await start(client, device_id=device)
    await client.post("/api/responses", json=answer(p2[0]), headers=auth2)
    status, flags, _ = latest_response()
    assert status == "suspect" and "duplicate_device" in flags


async def test_device_session_limit(client: httpx.AsyncClient) -> None:
    device = "99999999-2222-4333-8444-555555555555"
    codes = []
    for _ in range(9):
        resp = await client.post("/api/sessions", json=start_body(device_id=device))
        codes.append(resp.status_code)
    # in-process limiter (8/min per IP) or DB limit (10/h per device) must kick in
    assert 429 in codes


async def test_text_is_stored_as_typed(client: httpx.AsyncClient) -> None:
    auth, prompts = await start(client)
    typed = "Калай, крч бзр жок! <script>alert(1)</script> мен ертен келем, сосын сойлесеміз гой"
    await client.post("/api/responses", json=answer(prompts[0], typed), headers=auth)
    _, _, stored = latest_response()
    assert stored == typed  # stored verbatim; escaping is the renderer's job


async def test_answer_is_spooled_when_database_is_down(
    fresh_db: str, verifier: FakeVerifier, tmp_path
) -> None:
    import json

    from survey_api.db import Database, DbError
    from survey_api.main import create_app
    from survey_api.spool import Spool

    from .conftest import make_settings

    class FlakyDatabase(Database):
        async def submit_response(self, **kwargs: object) -> None:
            raise DbError("unavailable")

    app = create_app(
        make_settings(fresh_db), FlakyDatabase(fresh_db), verifier, Spool(str(tmp_path))
    )
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            auth, prompts = await start(c)
            resp = await c.post("/api/responses", json=answer(prompts[0]), headers=auth)
    assert resp.json() == {"ok": True}
    lines = (tmp_path / "responses.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0])["text"] == HONEST
