-- 학원 원장 직접 등록: 이메일 로그인(Supabase Auth) + 운영자 승인.
-- 1) 원장이 이메일 로그인 → owner_claims 에 인증 신청(대기)
-- 2) 운영자가 교육청 등록 전화번호로 확인 → owner_claims.status 를 'approved' 로 변경(admin_owner.sql 참고)
-- 3) 승인된 원장만 owner_profiles(학원 제공 정보)를 쓰고, 방문자는 승인된 정보만 봅니다.
-- Supabase 대시보드 → SQL Editor → New query 에 전체를 붙여넣고 Run 하세요. 여러 번 실행해도 됩니다.

create table if not exists public.owner_claims (
  id            bigint generated always as identity primary key,
  academy_id    text not null check (char_length(academy_id) between 1 and 20),
  user_id       uuid not null default auth.uid() references auth.users(id) on delete cascade,
  email         text,                                   -- 신청 시점 로그인 이메일(운영자 확인용, 공개 안 함)
  academy_name  text not null default '' check (char_length(academy_name) <= 100),
  academy_tel   text not null default '' check (char_length(academy_tel) <= 40),   -- 교육청 등록 전화(확인 전화용)
  role          text not null default '원장' check (role in ('원장', '부원장', '실장', '강사', '기타')),
  message       text not null default '' check (char_length(message) <= 500),     -- 확인 전화 가능한 시간 등
  status        text not null default 'pending' check (status in ('pending', 'approved', 'rejected', 'revoked')),
  created_at    timestamptz not null default now(),
  decided_at    timestamptz,
  unique (academy_id, user_id)
);
create index if not exists owner_claims_status_idx on public.owner_claims (status, created_at);

alter table public.owner_claims enable row level security;
revoke all on public.owner_claims from anon, authenticated;
grant select, insert on public.owner_claims to authenticated;
grant usage on all sequences in schema public to authenticated;
drop policy if exists owner_claims_own on public.owner_claims;
create policy owner_claims_own on public.owner_claims for select to authenticated using (user_id = auth.uid());
drop policy if exists owner_claims_new on public.owner_claims;
create policy owner_claims_new on public.owner_claims for insert to authenticated
  with check (user_id = auth.uid() and status = 'pending' and decided_at is null);

-- 신청할 때 이메일은 로그인 정보에서 채우고(사칭 방지), 한 계정이 하루 5건까지만 신청
create or replace function public.owner_claims_fill() returns trigger
language plpgsql security definer set search_path = public as $$
declare n int;
begin
  new.email := (select email from auth.users where id = auth.uid());
  select count(*) into n from public.owner_claims where user_id = auth.uid() and created_at > now() - interval '1 day';
  if n >= 5 then raise exception '신청은 하루 5건까지 할 수 있어요' using errcode = 'P0001'; end if;
  return new;
end $$;
drop trigger if exists owner_claims_fill on public.owner_claims;
create trigger owner_claims_fill before insert on public.owner_claims for each row execute function public.owner_claims_fill();

-- 승인 여부(정책에서 사용). 한 학원에 승인된 담당자가 여럿이면 누구나 그 학원 정보를 고칠 수 있다
create or replace function public.is_owner(aid text, uid uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.owner_claims where academy_id = aid and user_id = uid and status = 'approved');
$$;
revoke all on function public.is_owner(text, uuid) from public;
grant execute on function public.is_owner(text, uuid) to anon, authenticated;
create or replace function public.is_owned(aid text) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.owner_claims where academy_id = aid and status = 'approved');
$$;
revoke all on function public.is_owned(text) from public;
grant execute on function public.is_owned(text) to anon, authenticated;

create table if not exists public.owner_profiles (
  academy_id     text primary key check (char_length(academy_id) between 1 and 20),
  user_id        uuid not null default auth.uid() references auth.users(id) on delete cascade,
  intro          text not null default '' check (char_length(intro) <= 500),
  shuttle        text not null default '' check (shuttle in ('', 'Y', 'N')),
  shuttle_areas  text not null default '' check (char_length(shuttle_areas) <= 300),
  fee_note       text not null default '' check (char_length(fee_note) <= 500),
  timetable      text not null default '' check (char_length(timetable) <= 800),
  phone          text not null default '' check (char_length(phone) <= 40),
  website        text not null default '' check (website = '' or (website ~* '^https://' and char_length(website) <= 300)),
  notice         text not null default '' check (char_length(notice) <= 500),
  hidden         boolean not null default false,             -- 운영자가 숨길 때
  updated_at     timestamptz not null default now()
);
alter table public.owner_profiles enable row level security;
revoke all on public.owner_profiles from anon, authenticated;
grant select (academy_id, intro, shuttle, shuttle_areas, fee_note, timetable, phone, website, notice, updated_at, hidden) on public.owner_profiles to anon, authenticated;
grant insert (academy_id, intro, shuttle, shuttle_areas, fee_note, timetable, phone, website, notice) on public.owner_profiles to authenticated;
grant update (academy_id, intro, shuttle, shuttle_areas, fee_note, timetable, phone, website, notice) on public.owner_profiles to authenticated;
-- 쓴 사람·수정 시각은 DB가 채운다(사이트가 보낸 값은 무시)
create or replace function public.owner_profiles_stamp() returns trigger language plpgsql as $$
begin
  new.updated_at := now();
  if auth.uid() is null then return new; end if;   -- 운영자(SQL Editor)는 그대로
  if tg_op = 'INSERT' then new.user_id := auth.uid(); new.hidden := false; else new.user_id := old.user_id; new.hidden := old.hidden; end if;
  return new;
end $$;
drop trigger if exists owner_profiles_stamp on public.owner_profiles;
create trigger owner_profiles_stamp before insert or update on public.owner_profiles for each row execute function public.owner_profiles_stamp();

drop policy if exists owner_profiles_read on public.owner_profiles;
create policy owner_profiles_read on public.owner_profiles for select to anon, authenticated
  using ((not hidden and public.is_owned(academy_id)) or public.is_owner(academy_id, auth.uid()));
drop policy if exists owner_profiles_insert on public.owner_profiles;
create policy owner_profiles_insert on public.owner_profiles for insert to authenticated
  with check (user_id = auth.uid() and public.is_owner(academy_id, auth.uid()));
drop policy if exists owner_profiles_update on public.owner_profiles;
create policy owner_profiles_update on public.owner_profiles for update to authenticated
  using (public.is_owner(academy_id, auth.uid()))
  with check (public.is_owner(academy_id, auth.uid()));

-- 승인 상태가 바뀌면 결정 시각 기록
create or replace function public.owner_claims_decided() returns trigger language plpgsql as $$
begin
  if new.status is distinct from old.status then new.decided_at := now(); end if;
  return new;
end $$;
drop trigger if exists owner_claims_decided on public.owner_claims;
create trigger owner_claims_decided before update on public.owner_claims for each row execute function public.owner_claims_decided();
