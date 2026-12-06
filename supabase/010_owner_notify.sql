-- 010: 원장 인증 신청이 들어오면 운영자에게 메일 알림 (009_owner.sql 다음에 실행)
-- 동작: owner_claims 에 새 신청이 들어오면 DB가 Resend 메일 API(https://api.resend.com/emails)로 알림을 보냅니다.
--       보내기는 pg_net 으로 비동기 처리하고, 설정이 없거나 실패해도 신청 저장은 막지 않습니다.
-- 준비(한 번만):
--   1) Database → Extensions 에서 pg_net 켜기(아래 create extension 이 대신 켜 줍니다)
--   2) Vault 에 비밀 두 개 넣기. 대시보드 Integrations(또는 Project Settings) → Vault → Add new secret 으로 넣거나, SQL Editor 에서:
--        select vault.create_secret('re_...여기에 Resend API 키...', 'owner_notify_resend_key');
--        select vault.create_secret('받을 운영자 메일 주소', 'owner_notify_to');
--      Resend 를 도메인 인증 없이 쓰면(보내는 주소 onboarding@resend.dev) Resend 가입 메일로만 받을 수 있습니다.
--      도메인을 인증했다면 보내는 주소도 넣으세요(선택): select vault.create_secret('알림 <no-reply@내도메인>', 'owner_notify_from');
-- 키와 주소는 Vault 에만 두고 이 파일이나 저장소에는 적지 않습니다.

create extension if not exists pg_net;

create or replace function public.owner_claims_notify() returns trigger
language plpgsql security definer set search_path = public as $$
declare k text; to_addr text; from_addr text; recent int;
begin
  select decrypted_secret into k from vault.decrypted_secrets where name = 'owner_notify_resend_key';
  select decrypted_secret into to_addr from vault.decrypted_secrets where name = 'owner_notify_to';
  select decrypted_secret into from_addr from vault.decrypted_secrets where name = 'owner_notify_from';
  if coalesce(k, '') = '' or coalesce(to_addr, '') = '' then return new; end if;   -- 설정 전이면 조용히 넘어감
  -- 한꺼번에 몰리면(가짜 계정 여러 개 등) 시간당 20통까지만
  select count(*) into recent from public.owner_claims where created_at > now() - interval '1 hour';
  if recent > 20 then return new; end if;
  perform net.http_post(
    url := 'https://api.resend.com/emails',
    headers := jsonb_build_object('Authorization', 'Bearer ' || k, 'Content-Type', 'application/json'),
    body := jsonb_build_object(
      'from', coalesce(nullif(from_addr, ''), '아이안심맵 알림 <onboarding@resend.dev>'),
      'to', jsonb_build_array(to_addr),
      'subject', '[아이안심맵] 원장 인증 신청: ' || left(coalesce(new.academy_name, new.academy_id), 60),
      -- 링크는 넣지 않습니다(메일 추적 주소로 바뀌어 회사망에서 막힐 수 있음)
      'text', concat_ws(E'\n',
        '새 원장 인증 신청이 들어왔어요.',
        '',
        '신청 번호(id): ' || new.id,
        '학원: ' || coalesce(new.academy_name, '') || ' (번호 ' || new.academy_id || ')',
        '신청서의 학원 전화: ' || coalesce(nullif(new.academy_tel, ''), '(없음)') || '  ← 사이트에서 학원을 열어 교육청 등록 번호와 같은지 꼭 확인',
        '직책: ' || coalesce(new.role, ''),
        '로그인 메일: ' || coalesce(new.email, ''),
        '메모: ' || coalesce(nullif(new.message, ''), '(없음)'),
        '신청 시각: ' || to_char(new.created_at at time zone 'Asia/Seoul', 'YYYY-MM-DD HH24:MI') || ' (한국 시각)',
        '',
        '처리 방법: 사이트에 나오는 교육청 등록 전화로 본인 확인 후 Supabase SQL Editor 에서',
        '  승인 → update public.owner_claims set status = ''approved'' where id = ' || new.id || ';',
        '  거절 → update public.owner_claims set status = ''rejected'' where id = ' || new.id || ';',
        '(신청서의 메모나 다른 번호로만 확인하지 마세요)')
    ),
    timeout_milliseconds := 5000);
  return new;
exception when others then
  return new;   -- 알림 실패가 신청을 막지 않게
end $$;
revoke all on function public.owner_claims_notify() from public, anon, authenticated;

drop trigger if exists owner_claims_notify on public.owner_claims;
create trigger owner_claims_notify after insert on public.owner_claims for each row execute function public.owner_claims_notify();

-- 시험 발송(선택): 아래 주석을 풀고 실행하면 가짜 신청 없이 알림 한 통을 보냅니다. 결과는 net._http_response 에서 확인.
-- select net.http_post(url := 'https://api.resend.com/emails',
--   headers := jsonb_build_object('Authorization', 'Bearer ' || (select decrypted_secret from vault.decrypted_secrets where name = 'owner_notify_resend_key'), 'Content-Type', 'application/json'),
--   body := jsonb_build_object('from', '아이안심맵 알림 <onboarding@resend.dev>', 'to', jsonb_build_array((select decrypted_secret from vault.decrypted_secrets where name = 'owner_notify_to')), 'subject', '[아이안심맵] 알림 시험', 'text', '알림 설정이 잘 됐어요.'));
-- select id, status_code, left(content::text, 200) as content, error_msg, created from net._http_response order by id desc limit 5;
