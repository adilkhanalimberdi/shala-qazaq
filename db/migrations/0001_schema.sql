-- Survey schema. Tables live in `survey`; the public API role never touches
-- them directly. It can only call the SECURITY DEFINER functions in `api`
-- (see 0002_api_functions.sql and db/grants.sql).

create schema if not exists survey;
create schema if not exists api;

revoke all on schema survey from public;
revoke all on schema api from public;

create table survey.prompts (
    id          integer generated always as identity primary key,
    key         text not null unique check (key ~ '^[a-z0-9_-]{2,64}$'),
    kind        text not null check (kind in ('explain', 'rewrite')),
    text_kk     text not null check (char_length(text_kk) between 5 and 400),
    text_ru     text not null check (char_length(text_ru) between 5 and 400),
    -- rewrite: the reference phrase written in standard Kazakh/Russian.
    target      text check (target is null or char_length(target) between 2 and 300),
    active      boolean not null default true,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now(),
    check ((kind = 'rewrite') = (target is not null))
);

create table survey.sessions (
    id               uuid primary key default gen_random_uuid(),
    created_at       timestamptz not null default now(),
    consent_version  text not null check (char_length(consent_version) <= 32),
    ui_lang          text not null check (ui_lang in ('kk', 'ru')),
    kk_layout        text not null check (kk_layout in ('yes', 'no', 'unsure')),
    platform         text not null check (platform in ('mobile', 'desktop', 'unknown')),
    device_hash      text not null check (char_length(device_hash) = 64),
    ip_hash          text not null check (char_length(ip_hash) = 64),
    status           text not null default 'ok' check (status in ('ok', 'suspect')),
    flags            text[] not null default '{}'
);
create index sessions_device_idx on survey.sessions (device_hash, created_at);
create index sessions_ip_idx on survey.sessions (ip_hash, created_at);

-- Which prompts a session was given. A response is accepted only for an
-- assigned prompt, so a client cannot pick prompts or flood one of them.
create table survey.assignments (
    session_id   uuid not null references survey.sessions (id) on delete cascade,
    prompt_id    integer not null references survey.prompts (id),
    assigned_at  timestamptz not null default now(),
    primary key (session_id, prompt_id)
);

create table survey.responses (
    id           bigint generated always as identity primary key,
    session_id   uuid not null,
    prompt_id    integer not null,
    text         text not null check (char_length(text) between 1 and 1200),
    text_hash    text not null check (char_length(text_hash) = 64),
    ms_elapsed   integer not null check (ms_elapsed between 0 and 86400000),
    keystrokes   integer not null check (keystrokes between 0 and 100000),
    pasted       boolean not null,
    status       text not null check (status in ('ok', 'suspect')),
    flags        text[] not null default '{}',
    created_at   timestamptz not null default now(),
    unique (session_id, prompt_id),
    foreign key (session_id, prompt_id) references survey.assignments (session_id, prompt_id) on delete cascade
);
create index responses_hash_idx on survey.responses (text_hash);
create index responses_created_idx on survey.responses (created_at);

-- Moderation decisions are kept apart from raw responses so nothing is
-- overwritten. The dataset export reads the latest decision per response.
create table survey.reviews (
    id           bigint generated always as identity primary key,
    response_id  bigint not null references survey.responses (id) on delete cascade,
    decision     text not null check (decision in ('keep', 'drop')),
    reviewer     text not null check (char_length(reviewer) between 1 and 64),
    note         text check (note is null or char_length(note) <= 500),
    created_at   timestamptz not null default now()
);
create index reviews_response_idx on survey.reviews (response_id, created_at desc);
