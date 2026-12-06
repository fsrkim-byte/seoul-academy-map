-- 스터디카페·독서실 이용요금과 영업시간을 위키에 함께 저장합니다.
-- Supabase 대시보드 → SQL Editor → New query 에 전체를 붙여넣고 Run 하세요. 여러 번 실행해도 됩니다.

alter table public.wiki_edits add column if not exists price text not null default '' check (char_length(price) <= 200);
alter table public.wiki_edits add column if not exists hours text not null default '' check (char_length(hours) <= 100);

-- 현재 판 뷰에 두 칸을 덧붙입니다(기존 칼럼 순서는 그대로, 새 칼럼은 맨 끝).
-- 칸 수가 다른 예전 뷰가 있어도 다시 실행할 수 있게 지우고 새로 만든다(권한은 아래에서 다시 줌)
drop view if exists public.wiki_current;
create or replace view public.wiki_current with (security_invoker = true) as
  select distinct on (academy_id) id, academy_id, shuttle, shuttle_areas, website, specialty, schools, memo, nickname, created_at,
         (select count(*) from public.wiki_edits e2 where e2.academy_id = e.academy_id) as edits,
         price, hours
  from public.wiki_edits e
  order by academy_id, id desc;
grant select on public.wiki_current to anon, authenticated;
