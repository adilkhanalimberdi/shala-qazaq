-- Applied by `survey-manage setup-db` after migrations, every time (idempotent).
-- The role itself is created by the same command, because its password
-- comes from the environment and must never be written into a SQL file.

revoke all on schema survey from survey_api;
revoke all on all tables in schema survey from survey_api;
revoke all on all sequences in schema survey from survey_api;
revoke create on schema public from survey_api;

grant usage on schema api to survey_api;
grant execute on function api.start_session(text, text, text, text, text, text, text, text[]) to survey_api;
grant execute on function api.assign_prompt(uuid, text) to survey_api;
grant execute on function api.assigned_prompt(uuid, integer) to survey_api;
grant execute on function api.submit_response(uuid, integer, text, text, integer, integer, boolean, text, text[]) to survey_api;

alter role survey_api set statement_timeout = '5s';
alter role survey_api set idle_in_transaction_session_timeout = '10s';
alter role survey_api set search_path = pg_catalog;
