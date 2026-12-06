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
