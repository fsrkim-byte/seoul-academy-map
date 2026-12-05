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
