-- 서울 학원 지도: 위키(셔틀·홈페이지·내신 학교 등)와 리뷰 저장소
-- Supabase 대시보드 → SQL Editor → New query 에 전체를 붙여넣고 Run 하세요. 여러 번 실행해도 됩니다.
-- 누구나(로그인 없이) 닉네임으로 쓰고 읽습니다. 고치거나 지우는 대신 "새 판"을 쌓는 위키 방식이라 이력이 모두 남습니다.

-- 1) 위키 편집 이력: 학원마다 마지막 판이 현재 정보입니다.
create table if not exists public.wiki_edits (
  id            bigint generated always as identity primary key,
  academy_id    text not null check (char_length(academy_id) between 1 and 20),
  shuttle       text not null default '' check (shuttle in ('Y', 'N', '')),
  shuttle_areas text not null default '' check (char_length(shuttle_areas) <= 200),
  website       text not null default '' check (char_length(website) <= 300 and (website = '' or website ~* '^https?://')),
  specialty     text not null default '' check (char_length(specialty) <= 200),
  schools       text not null default '' check (char_length(schools) <= 200),
  memo          text not null default '' check (char_length(memo) <= 500),
  nickname      text not null check (char_length(btrim(nickname)) between 1 and 20),
  summary       text not null default '' check (char_length(summary) <= 100),  -- 편집 요약(예: "되돌림 #12")
  created_at    timestamptz not null default now()
);
create index if not exists wiki_edits_academy_idx on public.wiki_edits (academy_id, id desc);

-- 현재 판(학원별 마지막 편집)
-- 칸 수가 다른 예전 뷰가 있어도 다시 실행할 수 있게 지우고 새로 만든다(권한은 아래에서 다시 줌)
drop view if exists public.wiki_current;
create or replace view public.wiki_current with (security_invoker = true) as
  select distinct on (academy_id) id, academy_id, shuttle, shuttle_areas, website, specialty, schools, memo, nickname, created_at,
         (select count(*) from public.wiki_edits e2 where e2.academy_id = e.academy_id) as edits
  from public.wiki_edits e
  order by academy_id, id desc;

-- 2) 리뷰
create table if not exists public.reviews (
  id          bigint generated always as identity primary key,
  academy_id  text not null check (char_length(academy_id) between 1 and 20),
  nickname    text not null check (char_length(btrim(nickname)) between 1 and 20),
  rating      smallint not null check (rating between 1 and 5),
  grade       text not null default '' check (char_length(grade) <= 20),
  body        text not null check (char_length(btrim(body)) between 5 and 1000),
  reports     integer not null default 0,
  hidden      boolean not null default false,
  created_at  timestamptz not null default now()
);
create index if not exists reviews_academy_idx on public.reviews (academy_id, id desc);

-- 학원별 리뷰 수와 평균 별점(숨겨진 리뷰 제외)
drop view if exists public.review_stats;   -- 칸이 다른 예전 뷰가 있어도 다시 실행할 수 있게
create or replace view public.review_stats with (security_invoker = true) as
  select academy_id, count(*)::int as n, round(avg(rating)::numeric, 1) as avg
  from public.reviews where not hidden group by academy_id;

-- 3) 권한: 읽기·새로 쓰기만 허용, 고치기·지우기는 막음(관리는 대시보드에서)
alter table public.wiki_edits enable row level security;
alter table public.reviews enable row level security;

drop policy if exists wiki_read on public.wiki_edits;
create policy wiki_read on public.wiki_edits for select to anon, authenticated using (true);
drop policy if exists wiki_write on public.wiki_edits;
create policy wiki_write on public.wiki_edits for insert to anon, authenticated with check (true);

drop policy if exists reviews_read on public.reviews;
create policy reviews_read on public.reviews for select to anon, authenticated using (not hidden);
drop policy if exists reviews_write on public.reviews;
create policy reviews_write on public.reviews for insert to anon, authenticated with check (reports = 0 and hidden = false);

grant select on public.wiki_current, public.review_stats to anon, authenticated;
grant select, insert on public.wiki_edits, public.reviews to anon, authenticated;
revoke update, delete on public.wiki_edits, public.reviews from anon, authenticated;

-- 4) 신고: 3번 신고되면 리뷰를 자동으로 숨김
create or replace function public.report_review(review_id bigint) returns void
language sql security definer set search_path = public as $$
  update public.reviews set reports = reports + 1, hidden = (reports + 1 >= 3) where id = review_id;
$$;
revoke all on function public.report_review(bigint) from public;
grant execute on function public.report_review(bigint) to anon, authenticated;

-- 5) 도배 방지: 같은 학원에 1분 안에 편집 5번, 리뷰 2번까지
create or replace function public.throttle() returns trigger language plpgsql as $$
declare n int;
begin
  execute format('select count(*) from %I.%I where academy_id = $1 and created_at > now() - interval ''1 minute''', TG_TABLE_SCHEMA, TG_TABLE_NAME)
    into n using new.academy_id;
  if n >= (case when TG_TABLE_NAME = 'reviews' then 2 else 5 end) then
    raise exception '잠시 뒤 다시 시도해 주세요' using errcode = 'P0001';
  end if;
  return new;
end $$;
drop trigger if exists wiki_throttle on public.wiki_edits;
create trigger wiki_throttle before insert on public.wiki_edits for each row execute function public.throttle();
drop trigger if exists reviews_throttle on public.reviews;
create trigger reviews_throttle before insert on public.reviews for each row execute function public.throttle();
