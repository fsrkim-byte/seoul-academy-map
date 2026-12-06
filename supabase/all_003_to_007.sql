-- 003~007 을 순서대로 합친 파일입니다(scripts/concat_sql.py 로 생성, 직접 고치지 마세요).
-- schema.sql 과 002_review_edit.sql 을 먼저 실행한 뒤, Supabase 대시보드 → SQL Editor → New query 에
-- 이 파일 전체를 붙여넣고 Run 하세요. 여러 번 실행해도 됩니다. 끝나면 check.sql 로 확인하세요.

-- ===================== 003_place_price_hours.sql =====================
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

-- ===================== 004_lesson_hours.sql =====================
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

-- ===================== 005_academy_checklist.sql =====================
-- 학원 상담 체크리스트(레벨테스트·숙제량·수업 방식·반 정원·추가 비용·방학 특강·점심)를 위키에 저장합니다.
-- 003, 004 를 먼저 실행한 뒤, Supabase 대시보드 → SQL Editor → New query 에 전체를 붙여넣고 Run 하세요. 여러 번 실행해도 됩니다.

alter table public.wiki_edits add column if not exists extra jsonb not null default '{}'::jsonb;
alter table public.wiki_edits drop constraint if exists wiki_edits_extra_check;
alter table public.wiki_edits add constraint wiki_edits_extra_check
  check (jsonb_typeof(extra) = 'object' and pg_column_size(extra) < 2000);

-- 현재 판 뷰 맨 끝에 extra 칸을 덧붙입니다.
-- 칸 수가 다른 예전 뷰가 있어도 다시 실행할 수 있게 지우고 새로 만든다(권한은 아래에서 다시 줌)
drop view if exists public.wiki_current;
create or replace view public.wiki_current with (security_invoker = true) as
  select distinct on (academy_id) id, academy_id, shuttle, shuttle_areas, website, specialty, schools, memo, nickname, created_at,
         (select count(*) from public.wiki_edits e2 where e2.academy_id = e.academy_id) as edits,
         price, hours, lesson, extra
  from public.wiki_edits e
  order by academy_id, id desc;
grant select on public.wiki_current to anon, authenticated;

-- ===================== 006_review_trust.sql =====================
-- 리뷰 키워드(태그)·수강 경험 표시·신뢰도 가중 별점
-- 002_review_edit.sql 을 실행한 뒤, Supabase 대시보드 → SQL Editor → New query 에 전체를 붙여넣고 Run 하세요. 여러 번 실행해도 됩니다.

-- 1) 칸 추가: 키워드(정해진 목록에서 최대 5개), 수강 기간, 실제로 다녔는지(작성자 본인 표시)
alter table public.reviews add column if not exists tags text[] not null default '{}';
alter table public.reviews add column if not exists period text not null default '';
alter table public.reviews add column if not exists attended boolean not null default false;

alter table public.reviews drop constraint if exists reviews_tags_check;
alter table public.reviews add constraint reviews_tags_check check (
  cardinality(tags) <= 5 and tags <@ array['관리 꼼꼼','설명 쉬움','실력 향상','상담 친절','숙제 많음','숙제 적당','진도 빠름','분위기 엄격','분위기 자유로움','시설 깨끗','셔틀 편함','가격 대비 좋음']::text[]);
alter table public.reviews drop constraint if exists reviews_period_check;
alter table public.reviews add constraint reviews_period_check check (char_length(period) <= 30);

-- 키워드를 고르면 내용은 짧아도 됩니다(키워드가 없으면 5자 이상)
alter table public.reviews drop constraint if exists reviews_body_check;
alter table public.reviews drop constraint if exists reviews_body_check2;
alter table public.reviews add constraint reviews_body_check2 check (char_length(body) <= 1000 and (char_length(btrim(body)) >= 5 or cardinality(tags) > 0));

grant select (tags, period, attended) on public.reviews to anon, authenticated;

-- 2) 수정 함수(키워드·기간·수강 경험 포함). 쓴 기기의 열쇠가 맞을 때만 고칩니다.
create or replace function public.update_review2(review_id bigint, token uuid, new_rating smallint, new_grade text, new_body text,
                                                 new_tags text[], new_period text, new_attended boolean)
returns void language plpgsql security definer set search_path = public as $$
begin
  if new_rating not between 1 and 5 or char_length(coalesce(new_grade, '')) > 20 then
    raise exception '입력 값을 확인해 주세요' using errcode = 'P0001';
  end if;
  update public.reviews set rating = new_rating, grade = coalesce(new_grade, ''), body = coalesce(new_body, ''),
         tags = coalesce(new_tags, '{}'), period = coalesce(new_period, ''), attended = coalesce(new_attended, false), updated_at = now()
   where id = review_id and edit_token is not null and edit_token = token;
  if not found then raise exception '이 기기에서 쓴 리뷰만 고칠 수 있습니다' using errcode = 'P0001'; end if;
end $$;
revoke all on function public.update_review2(bigint, uuid, smallint, text, text, text[], text, boolean) from public;
grant execute on function public.update_review2(bigint, uuid, smallint, text, text, text[], text, boolean) to anon, authenticated;

-- 3) 학원별 통계: 신뢰도 가중 평균(avg), 단순 평균(raw_avg), 키워드 집계(tags), 수강 경험 리뷰 수(attended_n)
--    가중치: 수강 경험 표시 ×1.5 / 같은 학원에 하루(24시간) 안에 3개 이상 몰린 리뷰 ×0.5
--           / 키워드 없이 아주 짧은(15자 미만) 만점·최저점 리뷰 ×0.5
drop view if exists public.review_stats;   -- 칸이 다른 예전 뷰가 있어도 다시 실행할 수 있게
create or replace view public.review_stats with (security_invoker = true) as
  with w as (
    select r1.academy_id, r1.rating, r1.attended,
      (case when r1.attended then 1.5 else 1 end)
      * (case when (select count(*) from public.reviews r2
                     where r2.academy_id = r1.academy_id and not r2.hidden and r2.id <> r1.id
                       and abs(extract(epoch from r2.created_at - r1.created_at)) < 86400) >= 2 then 0.5 else 1 end)
      * (case when r1.rating in (1, 5) and char_length(btrim(r1.body)) < 15 and cardinality(r1.tags) = 0 and not r1.attended then 0.5 else 1 end) as wt
    from public.reviews r1 where not r1.hidden)
  select w.academy_id, count(*)::int as n, round((sum(w.wt * w.rating) / sum(w.wt))::numeric, 1) as avg,
         round(avg(w.rating)::numeric, 1) as raw_avg,
         (select coalesce(jsonb_object_agg(t, c), '{}'::jsonb)
            from (select t, count(*) as c from public.reviews r3, unnest(r3.tags) as t
                   where r3.academy_id = w.academy_id and not r3.hidden group by t) x) as tags,
         count(*) filter (where w.attended)::int as attended_n
  from w group by w.academy_id;
grant select on public.review_stats to anon, authenticated;

-- ===================== 007_qna.sql =====================
-- 우리 동네 질문(Q&A): 구·동 단위로 학원·교육 질문과 답글을 나눕니다.
-- Supabase 대시보드 → SQL Editor → New query 에 전체를 붙여넣고 Run 하세요. 여러 번 실행해도 됩니다.

create table if not exists public.qna (
  id          bigint generated always as identity primary key,
  gu          text not null check (char_length(gu) between 2 and 10),
  dong        text not null default '' check (char_length(dong) <= 20),
  parent_id   bigint references public.qna(id) on delete cascade,
  nickname    text not null check (char_length(btrim(nickname)) between 1 and 20),
  body        text not null check (char_length(btrim(body)) between 2 and 1000),
  edit_token  uuid,
  reports     integer not null default 0,
  hidden      boolean not null default false,
  created_at  timestamptz not null default now()
);
create index if not exists qna_gu_idx on public.qna (gu, id desc);
create index if not exists qna_parent_idx on public.qna (parent_id);

alter table public.qna enable row level security;
drop policy if exists qna_read on public.qna;
create policy qna_read on public.qna for select to anon, authenticated using (not hidden);
drop policy if exists qna_write on public.qna;
create policy qna_write on public.qna for insert to anon, authenticated with check (reports = 0 and hidden = false);

-- 열쇠(edit_token) 칸은 읽을 수 없게
revoke all on public.qna from anon, authenticated;
grant select (id, gu, dong, parent_id, nickname, body, reports, hidden, created_at) on public.qna to anon, authenticated;
grant insert (gu, dong, parent_id, nickname, body, edit_token) on public.qna to anon, authenticated;

-- 신고 3번이면 숨김
create or replace function public.report_qna(qna_id bigint) returns void
language sql security definer set search_path = public as $$
  update public.qna set reports = reports + 1, hidden = (reports + 1 >= 3) where id = qna_id;
$$;
revoke all on function public.report_qna(bigint) from public;
grant execute on function public.report_qna(bigint) to anon, authenticated;

-- 쓴 기기만 지우기
create or replace function public.delete_qna(qna_id bigint, token uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  delete from public.qna where id = qna_id and edit_token is not null and edit_token = token;
  if not found then raise exception '이 기기에서 쓴 글만 지울 수 있습니다' using errcode = 'P0001'; end if;
end $$;
revoke all on function public.delete_qna(bigint, uuid) from public;
grant execute on function public.delete_qna(bigint, uuid) to anon, authenticated;

-- 도배 방지: 같은 구에 1분 안에 5개까지
create or replace function public.qna_throttle() returns trigger language plpgsql as $$
declare n int;
begin
  select count(*) into n from public.qna where gu = new.gu and created_at > now() - interval '1 minute';
  if n >= 5 then raise exception '잠시 뒤 다시 시도해 주세요' using errcode = 'P0001'; end if;
  return new;
end $$;
drop trigger if exists qna_throttle on public.qna;
create trigger qna_throttle before insert on public.qna for each row execute function public.qna_throttle();

