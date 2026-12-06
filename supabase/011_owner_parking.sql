-- 011: 학원 제공 정보에 「주차 안내」 칸 추가 (009_owner.sql 다음에 실행, 여러 번 실행해도 됨)
-- 예: "건물 지하 주차 1시간 무료(데스크에서 등록)", "학원 앞 정차 불가 — 뒤편 공영주차장 이용"
alter table public.owner_profiles add column if not exists parking text not null default '' check (char_length(parking) <= 300);
grant select (parking) on public.owner_profiles to anon, authenticated;
grant insert (parking), update (parking) on public.owner_profiles to authenticated;
