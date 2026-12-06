-- 셔틀 한 번 탭 제보: 학원 상세의 「운행해요 / 안 해요」 버튼.
-- 기기마다 학원 하나에 한 표(다시 누르면 바꾸거나 취소). 표 자체는 읽을 수 없고, 학원별 집계(shuttle_stats)만 공개합니다.
-- Supabase 대시보드 → SQL Editor → New query 에 전체를 붙여넣고 Run 하세요. 여러 번 실행해도 됩니다.

create table if not exists public.shuttle_votes (
  academy_id  text not null check (char_length(academy_id) between 1 and 20),
  voter       uuid not null,
  vote        boolean not null,               -- true 운행, false 운행 안 함
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  primary key (academy_id, voter)
);
create index if not exists shuttle_votes_voter_idx on public.shuttle_votes (voter, updated_at desc);

alter table public.shuttle_votes enable row level security;
revoke all on public.shuttle_votes from anon, authenticated;   -- 직접 읽기·쓰기 금지(아래 함수로만)

drop view if exists public.shuttle_stats;
create view public.shuttle_stats as
  select academy_id,
         count(*) filter (where vote)     as yes,
         count(*) filter (where not vote) as no,
         max(updated_at)                  as updated_at
  from public.shuttle_votes group by academy_id;
grant select on public.shuttle_stats to anon, authenticated;

-- 표 던지기: v = true/false, null 이면 내 표 취소
create or replace function public.vote_shuttle(aid text, token uuid, v boolean) returns void
language plpgsql security definer set search_path = public as $$
declare n int;
begin
  if aid is null or char_length(aid) not between 1 and 20 or token is null then
    raise exception '잘못된 요청입니다' using errcode = 'P0001';
  end if;
  -- 도배 방지: 한 기기는 1분에 20번, 한 학원은 1분에 10번까지
  select count(*) into n from public.shuttle_votes where voter = token and updated_at > now() - interval '1 minute';
  if n >= 20 then raise exception '잠시 뒤 다시 시도해 주세요' using errcode = 'P0001'; end if;
  select count(*) into n from public.shuttle_votes where academy_id = aid and updated_at > now() - interval '1 minute';
  if n >= 10 then raise exception '잠시 뒤 다시 시도해 주세요' using errcode = 'P0001'; end if;
  if v is null then
    delete from public.shuttle_votes where academy_id = aid and voter = token;
  else
    insert into public.shuttle_votes (academy_id, voter, vote) values (aid, token, v)
    on conflict (academy_id, voter) do update set vote = excluded.vote, updated_at = now();
  end if;
end $$;
revoke all on function public.vote_shuttle(text, uuid, boolean) from public;
grant execute on function public.vote_shuttle(text, uuid, boolean) to anon, authenticated;
