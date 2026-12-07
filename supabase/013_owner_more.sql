-- 013: 학원 제공 정보에 「강사 소개」「반 정원」「일정(모집·레벨테스트·설명회·개강)」 칸 추가
-- 009_owner.sql 다음에 실행. 여러 번 실행해도 됩니다.
-- 학부모가 학원을 고를 때 가장 많이 보는 것이 강사 역량(80.9%)·교육 일정(71.3%)이라, 원장이 직접 올릴 수 있게 한다.
-- events 예: [{"t":"설명회","d":"2027-01-09","n":"예비 중1 학부모 설명회, 오후 2시"},
--             {"t":"모집","d":"2027-01-02","e":"2027-02-20","n":"예비 초4 신규반"}]

alter table public.owner_profiles add column if not exists teachers text not null default '' check (char_length(teachers) <= 800);
alter table public.owner_profiles add column if not exists class_size text not null default '' check (char_length(class_size) <= 200);
alter table public.owner_profiles add column if not exists events jsonb not null default '[]'::jsonb;

-- 일정 모양 검사: 배열, 10개까지, 항목마다 종류·날짜(YYYY-MM-DD)·끝 날짜(선택)·메모(100자)
create or replace function public.owner_events_ok(ev jsonb) returns boolean
language sql immutable set search_path = '' as $$
  select jsonb_typeof(ev) = 'array' and jsonb_array_length(ev) <= 10 and octet_length(ev::text) <= 3000
    and not exists (
      select 1 from jsonb_array_elements(ev) x
      where jsonb_typeof(x) <> 'object'
         or (x ->> 't') is null or (x ->> 't') not in ('모집', '레벨테스트', '설명회', '개강')
         or coalesce(x ->> 'd', '') !~ '^\d{4}-\d{2}-\d{2}$'
         or (x ? 'e' and coalesce(x ->> 'e', '') !~ '^\d{4}-\d{2}-\d{2}$')
         or char_length(coalesce(x ->> 'n', '')) > 100
    );
$$;
alter table public.owner_profiles drop constraint if exists owner_profiles_events_check;
alter table public.owner_profiles add constraint owner_profiles_events_check check (public.owner_events_ok(events));

grant select (teachers, class_size, events) on public.owner_profiles to anon, authenticated;
grant insert (teachers, class_size, events), update (teachers, class_size, events) on public.owner_profiles to authenticated;
