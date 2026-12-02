-- 리뷰 수정·삭제: 리뷰를 쓴 기기만 고칠 수 있게 합니다.
-- Supabase → SQL Editor → New query 에 붙여넣고 Run 하세요. 여러 번 실행해도 됩니다.
-- 리뷰를 쓸 때 브라우저가 비밀 열쇠(edit_token)를 만들어 함께 저장하고, 그 기기에만 보관합니다.
-- 열쇠는 누구도 읽을 수 없고, 수정·삭제 함수만 열쇠가 맞는지 확인합니다.

alter table public.reviews add column if not exists edit_token uuid;
alter table public.reviews add column if not exists updated_at timestamptz;

-- 열쇠 칸은 읽을 수 없게: 표 전체 읽기 권한을 빼고 나머지 칸만 읽기 허용
revoke select on public.reviews from anon, authenticated;
grant select (id, academy_id, nickname, rating, grade, body, reports, hidden, created_at, updated_at) on public.reviews to anon, authenticated;

create or replace function public.update_review(review_id bigint, token uuid, new_rating smallint, new_grade text, new_body text)
returns void language plpgsql security definer set search_path = public as $$
begin
  if new_rating not between 1 and 5 or char_length(btrim(new_body)) not between 5 and 1000 or char_length(coalesce(new_grade, '')) > 20 then
    raise exception '입력 값을 확인해 주세요' using errcode = 'P0001';
  end if;
  update public.reviews set rating = new_rating, grade = coalesce(new_grade, ''), body = new_body, updated_at = now()
   where id = review_id and edit_token is not null and edit_token = token;
  if not found then raise exception '이 기기에서 쓴 리뷰만 고칠 수 있습니다' using errcode = 'P0001'; end if;
end $$;

create or replace function public.delete_review(review_id bigint, token uuid)
returns void language plpgsql security definer set search_path = public as $$
begin
  delete from public.reviews where id = review_id and edit_token is not null and edit_token = token;
  if not found then raise exception '이 기기에서 쓴 리뷰만 지울 수 있습니다' using errcode = 'P0001'; end if;
end $$;

revoke all on function public.update_review(bigint, uuid, smallint, text, text) from public;
revoke all on function public.delete_review(bigint, uuid) from public;
grant execute on function public.update_review(bigint, uuid, smallint, text, text) to anon, authenticated;
grant execute on function public.delete_review(bigint, uuid) to anon, authenticated;
