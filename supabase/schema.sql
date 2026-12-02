-- Zero xG game server: player names, friends' groups and the daily trivia.
--
-- Set-up, once: in your Supabase project open SQL Editor > New query, paste this whole file and press Run.
-- Running it again after an update is safe: it keeps every player, group, question and score.
--
-- How it stays fair:
--   * Players never read the tables. Everything goes through the functions below, which check who is asking.
--   * A question's text is sent only when the player starts it; the start time is the database's clock.
--   * The correct answer is sent only after the player has answered, or the time is up. One try per question.
--   * Options are shown in a different order to each player, so "it's B" doesn't help a friend.
--   * Questions are written by the GitHub workflow with the secret key; a question can't change once its
--     day has begun, and scores can't be edited or deleted by players.

create schema if not exists private;          -- helpers, not reachable through the API
revoke all on schema private from public;

-- ------------------------------------------------------------------------------------------------ tables

create table if not exists public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  name text not null,
  created_at timestamptz not null default now(),
  constraint profiles_name_ok check (char_length(name) between 3 and 20
                                     and name ~ '^[[:alnum:]]([[:alnum:] _.-]*[[:alnum:]])?$')
);
create unique index if not exists profiles_name_unique on public.profiles (lower(name));

create table if not exists public.groups (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(name) between 3 and 30),
  code text not null unique,
  owner uuid not null references public.profiles (id) on delete cascade,
  created_at timestamptz not null default now()
);

create table if not exists public.group_members (
  group_id uuid not null references public.groups (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  joined_at timestamptz not null default now(),
  primary key (group_id, user_id)
);
create index if not exists group_members_user on public.group_members (user_id);

create table if not exists public.trivia_questions (
  day date not null,
  tier smallint not null check (tier between 1 and 3),          -- 1 easy, 2 medium, 3 hard
  key text not null unique,                                      -- the same question is never asked twice
  kind text not null,
  league text,
  prompt text not null,
  options jsonb not null check (jsonb_typeof(options) = 'array' and jsonb_array_length(options) between 2 and 4),
  answer smallint not null,                                      -- position in options
  ordered boolean not null default false,                        -- numbers keep their order for everyone
  note text,
  source text,
  created_at timestamptz not null default now(),
  primary key (day, tier),
  check (answer >= 0 and answer < jsonb_array_length(options))
);

create table if not exists public.trivia_attempts (
  user_id uuid not null references public.profiles (id) on delete cascade,
  day date not null,
  tier smallint not null,
  started_at timestamptz not null default now(),
  answered_at timestamptz,
  choice smallint,                                               -- null: no answer (time ran out)
  correct boolean not null default false,
  points smallint not null default 0,
  ms integer,                                                    -- time taken, capped at the limit
  primary key (user_id, day, tier),
  foreign key (day, tier) references public.trivia_questions (day, tier) on delete restrict
);
create index if not exists trivia_attempts_day on public.trivia_attempts (day);

alter table public.profiles enable row level security;
alter table public.groups enable row level security;
alter table public.group_members enable row level security;
alter table public.trivia_questions enable row level security;
alter table public.trivia_attempts enable row level security;
-- No policies on purpose: with row level security on and no policy, the API can read and write nothing.
revoke all on public.profiles, public.groups, public.group_members, public.trivia_questions,
              public.trivia_attempts from anon, authenticated;

-- ----------------------------------------------------------------------------------------------- helpers

-- The trivia day: a new set at midnight India time, for everyone.
create or replace function private.today() returns date
language sql stable set search_path = '' as $$ select (now() at time zone 'Asia/Kolkata')::date $$;

create or replace function private.seconds(t smallint) returns integer
language sql immutable set search_path = '' as $$ select case t when 1 then 15 when 2 then 20 else 25 end $$;

-- Answers that arrive up to 3 seconds after the limit still count, to allow for a slow connection.
create or replace function private.grace() returns interval
language sql immutable set search_path = '' as $$ select interval '3 seconds' $$;

create or replace function private.expired(a public.trivia_attempts) returns boolean
language sql stable set search_path = '' as $$
  select a.answered_at is null
     and now() > a.started_at + make_interval(secs => private.seconds(a.tier)) + private.grace()
$$;

-- This player's options as [{id, text}]: id is the position in the stored list; the order differs per player
-- unless the question keeps its order (numbers, home/draw/away, true/false).
create or replace function private.options_for(q public.trivia_questions, uid uuid) returns jsonb
language sql stable set search_path = '' as $$
  select jsonb_agg(jsonb_build_object('id', o.i - 1, 'text', o.t)
                   order by case when q.ordered then o.i end, md5(uid::text || q.day::text || q.tier::text || o.t))
  from jsonb_array_elements_text(q.options) with ordinality as o(t, i)
$$;

create or replace function private.uid() returns uuid
language plpgsql stable set search_path = '' as $$
declare u uuid := auth.uid();
begin
  if u is null then raise exception 'Sign in to play.' using errcode = '28000'; end if;
  return u;
end $$;

create or replace function private.player() returns uuid
language plpgsql stable set search_path = '' as $$
declare u uuid := private.uid();
begin
  if not exists (select 1 from public.profiles where id = u) then
    raise exception 'Choose a name first.' using errcode = 'P0001';
  end if;
  return u;
end $$;

-- ------------------------------------------------------------------------------------------------ player

create or replace function public.me() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare u uuid := private.uid();
begin
  return jsonb_build_object(
    'name', (select name from public.profiles where id = u),
    'groups', coalesce((
      select jsonb_agg(jsonb_build_object('id', g.id, 'name', g.name, 'code', g.code, 'owner', g.owner = u,
                                          'members', (select count(*) from public.group_members x where x.group_id = g.id))
                       order by g.name)
      from public.groups g join public.group_members m on m.group_id = g.id and m.user_id = u), '[]'::jsonb));
end $$;

create or replace function public.set_name(p_name text) returns jsonb
language plpgsql volatile security definer set search_path = '' as $$
declare u uuid := private.uid(); n text := btrim(regexp_replace(coalesce(p_name, ''), '\s+', ' ', 'g'));
begin
  if char_length(n) < 3 or char_length(n) > 20 or n !~ '^[[:alnum:]]([[:alnum:] _.-]*[[:alnum:]])?$' then
    raise exception 'Use 3 to 20 letters or numbers (spaces, dots, dashes and underscores are fine inside).'
      using errcode = 'P0001';
  end if;
  if exists (select 1 from public.profiles where lower(name) = lower(n) and id <> u) then
    raise exception 'That name is taken.' using errcode = 'P0001';
  end if;
  insert into public.profiles (id, name) values (u, n) on conflict (id) do update set name = excluded.name;
  return public.me();
end $$;

-- ------------------------------------------------------------------------------------------------ groups

create or replace function public.group_create(p_name text) returns jsonb
language plpgsql volatile security definer set search_path = '' as $$
declare u uuid := private.player(); n text := btrim(coalesce(p_name, '')); c text; g uuid;
begin
  if char_length(n) < 3 or char_length(n) > 30 then
    raise exception 'Group names are 3 to 30 characters.' using errcode = 'P0001';
  end if;
  if (select count(*) from public.groups where owner = u) >= 10 then
    raise exception 'You can run up to 10 groups.' using errcode = 'P0001';
  end if;
  loop
    c := upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 6));
    exit when not exists (select 1 from public.groups where code = c);
  end loop;
  insert into public.groups (name, code, owner) values (n, c, u) returning id into g;
  insert into public.group_members (group_id, user_id) values (g, u);
  return jsonb_build_object('id', g, 'name', n, 'code', c);
end $$;

create or replace function public.group_join(p_code text) returns jsonb
language plpgsql volatile security definer set search_path = '' as $$
declare u uuid := private.player(); c text := translate(upper(btrim(coalesce(p_code, ''))), 'OIL', '011');
        g public.groups;
begin
  select * into g from public.groups where code = c;
  if g.id is null then raise exception 'No group has that code.' using errcode = 'P0001'; end if;
  if (select count(*) from public.group_members where user_id = u) >= 30 then
    raise exception 'You are in 30 groups already.' using errcode = 'P0001';
  end if;
  if (select count(*) from public.group_members where group_id = g.id) >= 500 then
    raise exception 'That group is full.' using errcode = 'P0001';
  end if;
  insert into public.group_members (group_id, user_id) values (g.id, u) on conflict do nothing;
  return jsonb_build_object('id', g.id, 'name', g.name, 'code', g.code);
end $$;

-- Name of the group behind an invite code, so the page can ask "Join <name>?" before joining.
create or replace function public.group_peek(p_code text) returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('name', g.name, 'members', (select count(*) from public.group_members m where m.group_id = g.id))
  from public.groups g where g.code = translate(upper(btrim(coalesce(p_code, ''))), 'OIL', '011')
$$;

create or replace function public.group_leave(p_group uuid) returns jsonb
language plpgsql volatile security definer set search_path = '' as $$
declare u uuid := private.uid();
begin
  delete from public.group_members where group_id = p_group and user_id = u;
  delete from public.groups g where g.id = p_group
    and not exists (select 1 from public.group_members m where m.group_id = g.id);
  return public.me();
end $$;

-- ------------------------------------------------------------------------------------------------ trivia

-- Today's three questions for the signed-in player. A question shows its text once started ("open") and its
-- answer once answered or out of time ("done").
create or replace function public.trivia_today() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  u uuid := private.uid();
  d date := private.today();
  q public.trivia_questions;
  a public.trivia_attempts;
  secs integer;
  items jsonb := '[]'::jsonb;
  it jsonb;
begin
  for q in select * from public.trivia_questions where day = d order by tier loop
    select * into a from public.trivia_attempts where user_id = u and day = d and tier = q.tier;
    secs := private.seconds(q.tier);
    it := jsonb_build_object('tier', q.tier, 'points', q.tier, 'seconds', secs);
    if a.user_id is null then
      it := it || jsonb_build_object('state', 'new');
    elsif a.answered_at is null and not private.expired(a) then
      it := it || jsonb_build_object('state', 'open', 'prompt', q.prompt, 'options', private.options_for(q, u),
                                     'started', a.started_at,
                                     'deadline', a.started_at + make_interval(secs => secs));
    else
      it := it || jsonb_build_object('state', 'done', 'prompt', q.prompt, 'options', private.options_for(q, u),
                                     'choice', a.choice, 'answer', q.answer, 'correct', a.correct,
                                     'won', a.points, 'ms', coalesce(a.ms, secs * 1000),
                                     'timeout', a.choice is null, 'note', q.note, 'source', q.source);
    end if;
    items := items || jsonb_build_array(it);
  end loop;
  return jsonb_build_object('day', d, 'now', now(),
                            'next', ((d + 1)::timestamp at time zone 'Asia/Kolkata'),
                            'name', (select name from public.profiles where id = u),
                            'questions', items);
end $$;

-- Starts the clock on one of today's questions and returns today's state with its text. Starting again
-- (a refresh, a second tab) changes nothing: the clock keeps running from the first start.
create or replace function public.trivia_start(p_tier integer) returns jsonb
language plpgsql volatile security definer set search_path = '' as $$
declare u uuid := private.player(); d date := private.today();
begin
  if not exists (select 1 from public.trivia_questions where day = d and tier = p_tier) then
    raise exception 'There is no question at that level today.' using errcode = 'P0001';
  end if;
  insert into public.trivia_attempts (user_id, day, tier) values (u, d, p_tier) on conflict do nothing;
  return public.trivia_today();
end $$;

-- Records the answer (p_choice is an option id; null when the time ran out) and returns the result.
-- p_day is the day of the question, so an answer sent just after midnight still counts for its own day.
create or replace function public.trivia_answer(p_day date, p_tier integer, p_choice integer) returns jsonb
language plpgsql volatile security definer set search_path = '' as $$
declare
  u uuid := private.player();
  q public.trivia_questions;
  a public.trivia_attempts;
  secs integer;
  took integer;
  ok boolean;
begin
  if p_day is null or p_day < private.today() - 1 or p_day > private.today() then
    raise exception 'That question is closed.' using errcode = 'P0001';
  end if;
  select * into a from public.trivia_attempts where user_id = u and day = p_day and tier = p_tier for update;
  if a.user_id is null then raise exception 'Start the question first.' using errcode = 'P0001'; end if;
  select * into q from public.trivia_questions where day = p_day and tier = p_tier;
  secs := private.seconds(q.tier);
  if a.answered_at is null then
    took := floor(extract(epoch from (now() - a.started_at)) * 1000)::integer;
    ok := p_choice is not null and p_choice = q.answer
          and now() <= a.started_at + make_interval(secs => secs) + private.grace();
    update public.trivia_attempts
       set answered_at = now(), choice = p_choice, correct = ok, points = case when ok then q.tier else 0 end,
           ms = case when p_choice is null then secs * 1000 else least(took, secs * 1000) end   -- no answer: full time
     where user_id = u and day = p_day and tier = p_tier
     returning * into a;
  end if;
  return jsonb_build_object('day', p_day, 'tier', p_tier, 'choice', a.choice, 'answer', q.answer,
                            'correct', a.correct, 'won', a.points, 'ms', coalesce(a.ms, secs * 1000),
                            'timeout', a.choice is null, 'note', q.note, 'source', q.source);
end $$;

-- Leaderboard. p_period: 'today', 'week' (from Monday, India time) or 'all'. p_group: a group the caller
-- belongs to, or null for everyone. Ranked by points, then by less time taken. Questions still being played
-- are left out until they finish.
create or replace function public.trivia_board(p_period text default 'today', p_group uuid default null)
returns table (rank bigint, name text, points bigint, correct bigint, played bigint, ms bigint, days bigint, me boolean)
language sql stable security definer set search_path = '' as $$
  with span as (
    select case p_period when 'today' then private.today()
                         when 'week' then date_trunc('week', private.today()::timestamp)::date
                         else date '2000-01-01' end as lo,
           private.today() as hi
  ), allowed as (
    select m.user_id from public.group_members m
     where p_group is not null and m.group_id = p_group
       and exists (select 1 from public.group_members x where x.group_id = p_group and x.user_id = auth.uid())
  ), scores as (
    select a.user_id, sum(a.points)::bigint as points, count(*) filter (where a.correct) as correct,
           count(*) as played, sum(coalesce(a.ms, private.seconds(a.tier) * 1000))::bigint as ms,
           count(distinct a.day) as days
      from public.trivia_attempts a, span s
     where a.day between s.lo and s.hi
       and (a.answered_at is not null or private.expired(a))
       and (p_group is null or a.user_id in (select user_id from allowed))
     group by a.user_id
  ), ranked as (
    select rank() over (order by sc.points desc, sc.ms asc) as rank, p.name, sc.points, sc.correct, sc.played,
           sc.ms, sc.days, coalesce(sc.user_id = auth.uid(), false) as me
      from scores sc join public.profiles p on p.id = sc.user_id
  )
  select * from ranked where rank <= 100 or me order by rank, name
$$;

-- Past days (never today): every question with its answer, how many played it and how many got it right,
-- and the caller's own answer when signed in.
create or replace function public.trivia_archive(p_days integer default 7) returns jsonb
language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(day_json order by day desc), '[]'::jsonb) from (
    select q.day, jsonb_build_object('day', q.day, 'questions', jsonb_agg(jsonb_build_object(
             'tier', q.tier, 'prompt', q.prompt, 'options', q.options, 'answer', q.answer, 'note', q.note,
             'source', q.source,
             'players', (select count(*) from public.trivia_attempts a where a.day = q.day and a.tier = q.tier),
             'right', (select count(*) from public.trivia_attempts a where a.day = q.day and a.tier = q.tier and a.correct),
             'mine', (select jsonb_build_object('choice', a.choice, 'correct', a.correct) from public.trivia_attempts a
                       where a.day = q.day and a.tier = q.tier and a.user_id = auth.uid()))
             order by q.tier)) as day_json
      from public.trivia_questions q
     where q.day < private.today() and q.day >= private.today() - least(greatest(coalesce(p_days, 7), 1), 60)
     group by q.day) t
$$;

-- The caller's totals: points, days played, right answers per level, current and best streak of days played.
create or replace function public.trivia_stats() returns jsonb
language sql stable security definer set search_path = '' as $$
  with mine as (
    select * from public.trivia_attempts a
     where a.user_id = auth.uid() and (a.answered_at is not null or private.expired(a))
  ), days as (
    select distinct day from mine
  ), runs as (
    select min(day) as first, max(day) as last, count(*) as n
      from (select day, day - (row_number() over (order by day))::integer as grp from days) g group by grp
  )
  select jsonb_build_object(
    'points', coalesce((select sum(points) from mine), 0),
    'days', (select count(*) from days),
    'played', (select count(*) from mine),
    'right', (select count(*) from mine where correct),
    'by_tier', coalesce((select jsonb_object_agg(tier, jsonb_build_object('played', n, 'right', r))
                           from (select tier, count(*) as n, count(*) filter (where correct) as r from mine group by tier) t),
                        '{}'::jsonb),
    'streak', coalesce((select n from runs where last >= private.today() - 1 order by last desc limit 1), 0),
    'best', coalesce((select max(n) from runs), 0))
$$;

-- --------------------------------------------------------------------------- for the question workflow only

create or replace function public.trivia_keys() returns jsonb
language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(jsonb_build_object('day', day, 'tier', tier, 'key', key) order by day, tier), '[]'::jsonb)
    from public.trivia_questions
$$;

-- Replaces every set after today with the rows given and adds today's questions if any are missing.
-- Today's and earlier questions never change.
create or replace function public.trivia_put(rows jsonb) returns jsonb
language plpgsql volatile security definer set search_path = '' as $$
declare d date := private.today(); r jsonb; removed integer; added integer := 0;
begin
  delete from public.trivia_questions where day > d;
  get diagnostics removed = row_count;
  for r in select * from jsonb_array_elements(rows) loop
    continue when (r->>'day')::date < d;
    insert into public.trivia_questions (day, tier, key, kind, league, prompt, options, answer, ordered, note, source)
    values ((r->>'day')::date, (r->>'tier')::smallint, r->>'key', r->>'kind', r->>'league', r->>'prompt',
            r->'options', (r->>'answer')::smallint, coalesce((r->>'ordered')::boolean, false), r->>'note', r->>'source')
    on conflict do nothing;
    if found then added := added + 1; end if;
  end loop;
  return jsonb_build_object('replaced', removed, 'added', added,
                            'ready_until', (select max(day) from public.trivia_questions));
end $$;

-- ------------------------------------------------------------------------------------------------ access

revoke all on all functions in schema private from public, anon, authenticated;

do $$
declare f text;
begin
  foreach f in array array['me()', 'set_name(text)', 'group_create(text)', 'group_join(text)', 'group_peek(text)',
                           'group_leave(uuid)', 'trivia_today()', 'trivia_start(integer)',
                           'trivia_answer(date, integer, integer)', 'trivia_board(text, uuid)',
                           'trivia_archive(integer)', 'trivia_stats()', 'trivia_keys()', 'trivia_put(jsonb)'] loop
    execute format('revoke all on function public.%s from public, anon, authenticated', f);
  end loop;
  foreach f in array array['me()', 'set_name(text)', 'group_create(text)', 'group_join(text)', 'group_peek(text)',
                           'group_leave(uuid)', 'trivia_today()', 'trivia_start(integer)',
                           'trivia_answer(date, integer, integer)', 'trivia_stats()'] loop
    execute format('grant execute on function public.%s to authenticated', f);
  end loop;
  -- the public leaderboard and past questions can be read without signing in
  execute 'grant execute on function public.trivia_board(text, uuid) to anon, authenticated';
  execute 'grant execute on function public.trivia_archive(integer) to anon, authenticated';
  execute 'grant execute on function public.trivia_keys() to service_role';
  execute 'grant execute on function public.trivia_put(jsonb) to service_role';
end $$;

notify pgrst, 'reload schema';
