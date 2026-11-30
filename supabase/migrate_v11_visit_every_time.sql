-- v11: 접속자 수는 접속할 때마다 1씩 (30분 제한 없음)
create or replace function rp_visit(p_visitor text)
returns json language plpgsql security definer set search_path = public as $$
begin
  if p_visitor is null or char_length(p_visitor) not between 8 and 64 then raise exception 'bad visitor'; end if;
  insert into rp_visits(visitor) values (p_visitor);
  return rp_visit_stats();
end $$;
