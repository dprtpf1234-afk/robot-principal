-- v12: 랭킹을 학년별로 ('gr1'~'gr6'). 예전 학년군('g12','g34','g56')도 그대로 받는다. 클리어 화면의 내 순위도 같은 학년 안에서.
create or replace function rp_ranking_rows(p_group text, p_mode text)
returns table(player_id bigint, grade integer, cls integer, name text, best_ms bigint, at timestamptz, mode text, rank bigint)
language sql stable security definer set search_path = public as $$
  with best as (
    select distinct on (a.player_id) a.player_id, a.duration_ms, a.finished_at, a.mode
    from rp_attempts a
    where a.status = 'cleared' and a.mode <> 'free' and (p_mode = 'all' or a.mode = p_mode)
    order by a.player_id, a.duration_ms, a.finished_at
  )
  select b.player_id, p.grade, p.cls, p.name, b.duration_ms, b.finished_at, b.mode,
         row_number() over (order by b.duration_ms, b.finished_at)
  from best b join rp_players p on p.id = b.player_id
  where case
    when p_group ~ '^gr[1-6]$' then p.grade = substr(p_group, 3)::int
    when p_group = 'g12' then p.grade <= 2 when p_group = 'g34' then p.grade between 3 and 4 when p_group = 'g56' then p.grade >= 5
    when p_group = 'low' then p.grade <= 3 when p_group = 'high' then p.grade >= 4 else false end
$$;
-- rp_finish_attempt: grp := 'gr' || p.grade  (전체 정의는 schema.sql 끝부분)
