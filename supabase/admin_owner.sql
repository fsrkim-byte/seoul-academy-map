-- 운영자용: 학원 원장 인증 신청 처리. SQL Editor 에서 필요한 부분만 골라 실행하세요(운영자 권한으로 실행됩니다).

-- 1) 대기 중인 신청 보기
select id, created_at, academy_id, academy_name, academy_tel, role, email, message
from public.owner_claims where status = 'pending' order by created_at;

-- 2) 확인 방법: 사이트에서 그 학원을 열어 교육청 등록 전화번호(academy_tel 과 같은지)로 전화해
--    "아이안심맵에 ○○(email) 이름으로 인증 신청하셨나요?" 하고 확인합니다. 신청서의 연락처로만 확인하지 마세요.

-- 3) 승인 / 거절 (id 를 바꿔서 실행)
-- update public.owner_claims set status = 'approved' where id = 0;
-- update public.owner_claims set status = 'rejected' where id = 0;

-- 4) 승인 취소(정보는 남지만 사이트에서 사라짐)
-- update public.owner_claims set status = 'revoked' where id = 0;

-- 5) 학원 제공 정보 숨기기 / 다시 보이기
-- update public.owner_profiles set hidden = true where academy_id = '0';
-- update public.owner_profiles set hidden = false where academy_id = '0';

-- 6) 승인된 학원 목록
select c.academy_id, c.academy_name, c.role, c.email, c.decided_at, p.updated_at as info_updated
from public.owner_claims c left join public.owner_profiles p using (academy_id)
where c.status = 'approved' order by c.decided_at desc;
