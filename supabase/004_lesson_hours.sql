-- 학원 수업 시간(예: 주 2회 · 회당 3시간)을 위키에 저장합니다. 시간당 수강료 계산에 씁니다.
-- 003_place_price_hours.sql 을 먼저 실행한 뒤, Supabase 대시보드 → SQL Editor → New query 에 전체를 붙여넣고 Run 하세요. 여러 번 실행해도 됩니다.

alter table public.wiki_edits add column if not exists lesson text not null default '' check (char_length(lesson) <= 100);

-- 현재 판 뷰 맨 끝에 lesson 칸을 덧붙입니다.
-- 칸 수가 다른 예전 뷰가 있어도 다시 실행할 수 있게 지우고 새로 만든다(권한은 아래에서 다시 줌)
drop view if exists public.wiki_current;
create or replace view public.wiki_current with (security_invoker = true) as
  select distinct on (academy_id) id, academy_id, shuttle, shuttle_areas, website, specialty, schools, memo, nickname, created_at,
         (select count(*) from public.wiki_edits e2 where e2.academy_id = e.academy_id) as edits,
         price, hours, lesson
  from public.wiki_edits e
  order by academy_id, id desc;
grant select on public.wiki_current to anon, authenticated;
