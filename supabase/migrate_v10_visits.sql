-- v10: 접속자 수 = 첫 화면에 들어온 횟수 (같은 브라우저는 30분에 한 번만 센다)
create table if not exists rp_visits (
  id bigserial primary key,
  visitor text not null,
  at timestamptz not null default now()
);
create index if not exists rp_visits_visitor_at on rp_visits (visitor, at desc);
create index if not exists rp_visits_at on rp_visits (at);
alter table rp_visits enable row level security;

-- 지금까지의 누적(게임에 입장한 학생 수)은 시작값으로 이어 간다
insert into rp_settings(key, value)
  select 'visit_base', to_jsonb((select count(distinct player_id) from rp_attempts))
  on conflict (key) do nothing;

create or replace function rp_visit_stats()
returns json language sql stable security definer set search_path = public as $$
  select json_build_object(
    'today', (select count(*) from rp_visits where at >= (date_trunc('day', now() at time zone 'Asia/Seoul') at time zone 'Asia/Seoul')),
    'total', (select count(*) from rp_visits) + coalesce((select (value #>> '{}')::bigint from rp_settings where key = 'visit_base'), 0))
$$;

-- 접속 기록 + 숫자 돌려주기
create or replace function rp_visit(p_visitor text)
returns json language plpgsql security definer set search_path = public as $$
begin
  if p_visitor is null or char_length(p_visitor) not between 8 and 64 then raise exception 'bad visitor'; end if;
  if not exists (select 1 from rp_visits where visitor = p_visitor and at > now() - interval '30 minutes') then
    insert into rp_visits(visitor) values (p_visitor);
  end if;
  return rp_visit_stats();
end $$;
revoke execute on function rp_visit(text) from public;
grant execute on function rp_visit(text) to anon, authenticated;
