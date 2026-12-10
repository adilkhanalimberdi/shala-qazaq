-- The only entry points the public API role can call.
-- SECURITY DEFINER + fixed search_path: callers get exactly these operations
-- and nothing else (no SELECT/UPDATE/DELETE on the tables).
--
-- Custom SQLSTATEs (mapped to HTTP codes by the API):
--   RL429  rate limited
--   NA400  prompt not assigned to this session / unknown session
--   EX401  session expired
--   DU409  prompt already answered in this session
--   NP404  no prompt left to assign

create or replace function api.start_session(
    p_consent_version text,
    p_ui_lang         text,
    p_kk_layout       text,
    p_platform        text,
    p_device_hash     text,
    p_ip_hash         text,
    p_status          text,
    p_flags           text[]
) returns uuid
language plpgsql
security definer
set search_path = pg_catalog, pg_temp
as $$
declare
    v_id uuid;
begin
    if (select count(*) from survey.sessions
        where device_hash = p_device_hash
          and created_at > now() - interval '1 hour') >= 10 then
        raise exception 'rate_limited' using errcode = 'RL429';
    end if;

    -- Generous: a whole campus can sit behind one NAT address.
    if (select count(*) from survey.sessions
        where ip_hash = p_ip_hash
          and created_at > now() - interval '1 hour') >= 300 then
        raise exception 'rate_limited' using errcode = 'RL429';
    end if;

    insert into survey.sessions
        (consent_version, ui_lang, kk_layout, platform, device_hash, ip_hash, status, flags)
    values
        (p_consent_version, p_ui_lang, p_kk_layout, p_platform, p_device_hash, p_ip_hash,
         p_status, coalesce(p_flags, '{}'))
    returning id into v_id;

    return v_id;
end;
$$;

create or replace function api.assign_prompt(
    p_session uuid,
    p_kind    text
) returns table (id integer, kind text, text_kk text, text_ru text, target text)
language plpgsql
security definer
set search_path = pg_catalog, pg_temp
as $$
declare
    v_device   text;
    v_created  timestamptz;
    v_prompt   integer;
begin
    select s.device_hash, s.created_at into v_device, v_created
    from survey.sessions s where s.id = p_session;

    if v_device is null then
        raise exception 'unknown_session' using errcode = 'NA400';
    end if;
    if v_created < now() - interval '3 hours' then
        raise exception 'session_expired' using errcode = 'EX401';
    end if;
    if (select count(*) from survey.assignments a where a.session_id = p_session) >= 7 then
        raise exception 'rate_limited' using errcode = 'RL429';
    end if;

    -- Least-answered first, then random. Skip prompts this device has seen.
    select p.id into v_prompt
    from survey.prompts p
    left join (
        select r.prompt_id, count(*) as n from survey.responses r group by r.prompt_id
    ) c on c.prompt_id = p.id
    where p.active
      and p.kind = p_kind
      and not exists (
          select 1 from survey.assignments a
          join survey.sessions s on s.id = a.session_id
          where a.prompt_id = p.id and s.device_hash = v_device
      )
    order by coalesce(c.n, 0), random()
    limit 1;

    -- Device has seen every prompt of this kind: allow repeats across sessions.
    if v_prompt is null then
        select p.id into v_prompt
        from survey.prompts p
        where p.active
          and p.kind = p_kind
          and not exists (
              select 1 from survey.assignments a
              where a.prompt_id = p.id and a.session_id = p_session
          )
        order by random()
        limit 1;
    end if;

    if v_prompt is null then
        raise exception 'no_prompt' using errcode = 'NP404';
    end if;

    insert into survey.assignments (session_id, prompt_id) values (p_session, v_prompt);

    return query
        select p.id, p.kind, p.text_kk, p.text_ru, p.target
        from survey.prompts p where p.id = v_prompt;
end;
$$;

-- Lets the API validate an answer against the prompt it was given,
-- without being able to read the prompts table itself.
create or replace function api.assigned_prompt(
    p_session uuid,
    p_prompt  integer
) returns table (id integer, kind text, text_kk text, text_ru text, target text)
language sql
stable
security definer
set search_path = pg_catalog, pg_temp
as $$
    select p.id, p.kind, p.text_kk, p.text_ru, p.target
    from survey.assignments a
    join survey.prompts p on p.id = a.prompt_id
    where a.session_id = p_session and a.prompt_id = p_prompt;
$$;

create or replace function api.submit_response(
    p_session    uuid,
    p_prompt     integer,
    p_text       text,
    p_text_hash  text,
    p_ms_elapsed integer,
    p_keystrokes integer,
    p_pasted     boolean,
    p_status     text,
    p_flags      text[]
) returns void
language plpgsql
security definer
set search_path = pg_catalog, pg_temp
as $$
declare
    v_device   text;
    v_created  timestamptz;
    v_sstatus  text;
    v_kind     text;
    v_status   text := p_status;
    v_flags    text[] := coalesce(p_flags, '{}');
begin
    select s.device_hash, s.created_at, s.status into v_device, v_created, v_sstatus
    from survey.sessions s where s.id = p_session;

    if v_device is null then
        raise exception 'unknown_session' using errcode = 'NA400';
    end if;
    if v_created < now() - interval '3 hours' then
        raise exception 'session_expired' using errcode = 'EX401';
    end if;

    select p.kind into v_kind
    from survey.assignments a
    join survey.prompts p on p.id = a.prompt_id
    where a.session_id = p_session and a.prompt_id = p_prompt;

    if v_kind is null then
        raise exception 'not_assigned' using errcode = 'NA400';
    end if;

    if exists (select 1 from survey.responses r
               where r.session_id = p_session and r.prompt_id = p_prompt) then
        raise exception 'duplicate' using errcode = 'DU409';
    end if;

    if (select count(*) from survey.responses r
        join survey.sessions s on s.id = r.session_id
        where s.device_hash = v_device
          and r.created_at > now() - interval '1 hour') >= 20 then
        raise exception 'rate_limited' using errcode = 'RL429';
    end if;

    -- Same text from the same device: spam. Same free-form text from anyone:
    -- spam. Same short rewrite from different people is plausible: info only.
    if exists (select 1 from survey.responses r
               join survey.sessions s on s.id = r.session_id
               where r.text_hash = p_text_hash and s.device_hash = v_device) then
        v_flags := array_append(v_flags, 'duplicate_device');
        v_status := 'suspect';
    elsif exists (select 1 from survey.responses r where r.text_hash = p_text_hash) then
        if v_kind = 'explain' then
            v_flags := array_append(v_flags, 'duplicate_global');
            v_status := 'suspect';
        else
            v_flags := array_append(v_flags, 'same_as_other');
        end if;
    end if;

    if v_sstatus = 'suspect' then
        v_flags := array_append(v_flags, 'session_suspect');
        v_status := 'suspect';
    end if;

    insert into survey.responses
        (session_id, prompt_id, text, text_hash, ms_elapsed, keystrokes, pasted, status, flags)
    values
        (p_session, p_prompt, p_text, p_text_hash, p_ms_elapsed, p_keystrokes, p_pasted,
         v_status, v_flags);
exception
    when unique_violation then
        raise exception 'duplicate' using errcode = 'DU409';
end;
$$;

-- Functions are executable by PUBLIC by default in Postgres. Close that.
revoke all on function api.start_session(text, text, text, text, text, text, text, text[]) from public;
revoke all on function api.assign_prompt(uuid, text) from public;
revoke all on function api.assigned_prompt(uuid, integer) from public;
revoke all on function api.submit_response(uuid, integer, text, text, integer, integer, boolean, text, text[]) from public;
