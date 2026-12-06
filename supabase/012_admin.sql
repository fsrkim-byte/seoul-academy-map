-- 012: 운영자 관리 페이지(admin.html)용. 009_owner.sql 다음에 실행하세요(여러 번 실행해도 됩니다).
-- 관리 페이지는 메일 로그인 후, 아래 admins 표에 등록된 계정만 쓸 수 있습니다.
-- 모든 관리 동작은 아래 함수(admin_*)로만 하고, 함수마다 운영자인지 먼저 확인합니다.
--
-- 처음 한 번: 관리 페이지에서 본인 메일로 로그인(계정이 만들어짐)한 뒤, SQL Editor 에서
--   insert into public.admins (user_id) select id from auth.users where email = '본인 메일' on conflict do nothing;
-- 메일 주소는 이 파일이나 저장소에 적지 말고 SQL Editor 에서만 넣으세요.

create table if not exists public.admins (
  user_id    uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);
alter table public.admins enable row level security;
revoke all on public.admins from anon, authenticated;

create or replace function public.is_admin() returns boolean
language sql stable security definer set search_path = public as $$
  select auth.uid() is not null and exists (select 1 from public.admins where user_id = auth.uid());
$$;
revoke all on function public.is_admin() from public;
grant execute on function public.is_admin() to authenticated;

create or replace function public.admin_guard() returns void
language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception '운영자만 쓸 수 있어요' using errcode = '42501'; end if;
end $$;
revoke all on function public.admin_guard() from public;

-- 운영자는 학원 정보 숨김을 바꿀 수 있게(원장은 여전히 못 바꿈)
create or replace function public.owner_profiles_stamp() returns trigger language plpgsql as $$
begin
  new.updated_at := now();
  if auth.uid() is null or public.is_admin() then return new; end if;   -- SQL Editor·관리 페이지는 그대로
  if tg_op = 'INSERT' then new.user_id := auth.uid(); new.hidden := false; else new.user_id := old.user_id; new.hidden := old.hidden; end if;
  return new;
end $$;

-- ===== 내 상태 =====
create or replace function public.admin_me() returns jsonb
language sql stable security definer set search_path = public as $$
  select jsonb_build_object('admin', public.is_admin(), 'email', (select email from auth.users where id = auth.uid()),
    'counts', case when public.is_admin() then jsonb_build_object(
      'pending', (select count(*) from public.owner_claims where status = 'pending'),
      'claims', (select count(*) from public.owner_claims),
      'profiles', (select count(*) from public.owner_profiles),
      'reviews', (select count(*) from public.reviews),
      'qna', (select count(*) from public.qna)) end);
$$;

-- ===== 원장 인증 신청 =====
create or replace function public.admin_claims(st text default null) returns jsonb
language plpgsql stable security definer set search_path = public as $$
begin
  perform public.admin_guard();
  return coalesce((select jsonb_agg(to_jsonb(c) - 'user_id' || jsonb_build_object(
      'has_profile', exists (select 1 from public.owner_profiles p where p.academy_id = c.academy_id)) order by c.id desc)
    from public.owner_claims c where st is null or st = '' or c.status = st), '[]'::jsonb);
end $$;

create or replace function public.admin_claim_set(cid bigint, st text) returns void
language plpgsql security definer set search_path = public as $$
begin
  perform public.admin_guard();
  if st not in ('pending', 'approved', 'rejected', 'revoked') then raise exception '잘못된 상태: %', st; end if;
  update public.owner_claims set status = st where id = cid;
  if not found then raise exception '신청 %번을 찾지 못했어요', cid; end if;
end $$;

-- 신청 지우기. with_profile 이면 그 학원에 승인된 다른 담당자가 없을 때 학원 정보도 함께 지운다
create or replace function public.admin_claim_delete(cid bigint, with_profile boolean default false) returns void
language plpgsql security definer set search_path = public as $$
declare aid text;
begin
  perform public.admin_guard();
  delete from public.owner_claims where id = cid returning academy_id into aid;
  if aid is null then raise exception '신청 %번을 찾지 못했어요', cid; end if;
  if with_profile and not exists (select 1 from public.owner_claims where academy_id = aid and status = 'approved') then
    delete from public.owner_profiles where academy_id = aid;
  end if;
end $$;

-- ===== 원장이 입력한 학원 정보 =====
create or replace function public.admin_profiles() returns jsonb
language plpgsql stable security definer set search_path = public as $$
begin
  perform public.admin_guard();
  return coalesce((select jsonb_agg(to_jsonb(p) - 'user_id' || jsonb_build_object(
      'email', (select email from auth.users u where u.id = p.user_id),
      'approved', exists (select 1 from public.owner_claims c where c.academy_id = p.academy_id and c.status = 'approved'),
      'academy_name', (select c.academy_name from public.owner_claims c where c.academy_id = p.academy_id order by c.id desc limit 1)) order by p.updated_at desc)
    from public.owner_profiles p), '[]'::jsonb);
end $$;

create or replace function public.admin_profile_hide(aid text, h boolean) returns void
language plpgsql security definer set search_path = public as $$
begin
  perform public.admin_guard();
  update public.owner_profiles set hidden = h where academy_id = aid;
  if not found then raise exception '학원 정보(%)를 찾지 못했어요', aid; end if;
end $$;

create or replace function public.admin_profile_delete(aid text) returns void
language plpgsql security definer set search_path = public as $$
begin
  perform public.admin_guard();
  delete from public.owner_profiles where academy_id = aid;
  if not found then raise exception '학원 정보(%)를 찾지 못했어요', aid; end if;
end $$;

-- ===== 리뷰 =====
create or replace function public.admin_reviews(q text default '', lim int default 50, off int default 0) returns jsonb
language plpgsql stable security definer set search_path = public as $$
begin
  perform public.admin_guard();
  return jsonb_build_object(
    'total', (select count(*) from public.reviews r where coalesce(q, '') = '' or r.academy_id = q or r.nickname ilike '%' || q || '%' or r.body ilike '%' || q || '%'),
    'rows', coalesce((select jsonb_agg(to_jsonb(x) - 'edit_token' order by x.id desc) from (
      select * from public.reviews r
      where coalesce(q, '') = '' or r.academy_id = q or r.nickname ilike '%' || q || '%' or r.body ilike '%' || q || '%'
      order by r.id desc limit least(greatest(lim, 1), 200) offset greatest(off, 0)) x), '[]'::jsonb));
end $$;

create or replace function public.admin_review_hide(rid bigint, h boolean) returns void
language plpgsql security definer set search_path = public as $$
begin
  perform public.admin_guard();
  update public.reviews set hidden = h where id = rid;
  if not found then raise exception '리뷰 %번을 찾지 못했어요', rid; end if;
end $$;

create or replace function public.admin_review_delete(rid bigint) returns void
language plpgsql security definer set search_path = public as $$
begin
  perform public.admin_guard();
  delete from public.reviews where id = rid;
  if not found then raise exception '리뷰 %번을 찾지 못했어요', rid; end if;
end $$;

-- ===== 동네 질문 =====
create or replace function public.admin_qna(q text default '', lim int default 50, off int default 0) returns jsonb
language plpgsql stable security definer set search_path = public as $$
begin
  perform public.admin_guard();
  return jsonb_build_object(
    'total', (select count(*) from public.qna r where coalesce(q, '') = '' or r.gu = q or r.nickname ilike '%' || q || '%' or r.body ilike '%' || q || '%'),
    'rows', coalesce((select jsonb_agg(to_jsonb(x) - 'edit_token' order by x.id desc) from (
      select * from public.qna r
      where coalesce(q, '') = '' or r.gu = q or r.nickname ilike '%' || q || '%' or r.body ilike '%' || q || '%'
      order by r.id desc limit least(greatest(lim, 1), 200) offset greatest(off, 0)) x), '[]'::jsonb));
end $$;

create or replace function public.admin_qna_hide(qid bigint, h boolean) returns void
language plpgsql security definer set search_path = public as $$
begin
  perform public.admin_guard();
  update public.qna set hidden = h where id = qid;
  if not found then raise exception '글 %번을 찾지 못했어요', qid; end if;
end $$;

-- 질문을 지우면 달린 답글도 함께 지워진다(on delete cascade)
create or replace function public.admin_qna_delete(qid bigint) returns void
language plpgsql security definer set search_path = public as $$
begin
  perform public.admin_guard();
  delete from public.qna where id = qid;
  if not found then raise exception '글 %번을 찾지 못했어요', qid; end if;
end $$;

-- 사이트 방문자(anon)는 못 부르고, 로그인한 계정만 부를 수 있다(함수 안에서 운영자인지 다시 확인)
do $$
declare f text;
begin
  foreach f in array array['admin_me()', 'admin_claims(text)', 'admin_claim_set(bigint, text)', 'admin_claim_delete(bigint, boolean)',
    'admin_profiles()', 'admin_profile_hide(text, boolean)', 'admin_profile_delete(text)',
    'admin_reviews(text, int, int)', 'admin_review_hide(bigint, boolean)', 'admin_review_delete(bigint)',
    'admin_qna(text, int, int)', 'admin_qna_hide(bigint, boolean)', 'admin_qna_delete(bigint)'] loop
    execute format('revoke all on function public.%s from public, anon', f);
    execute format('grant execute on function public.%s to authenticated', f);
  end loop;
end $$;

notify pgrst, 'reload schema';
