-- 운영자용: 시험으로 넣은 리뷰·원장 인증 지우기. SQL Editor 에서 한 단계씩 골라 실행하세요.
-- 지우면 되돌릴 수 없습니다. 반드시 1) 로 먼저 보고, 지울 번호를 확인한 뒤 2)·3) 을 실행하세요.

-- ===== 1) 먼저 보기 =====
-- 리뷰(최근 순)
select id, academy_id, nickname, rating, left(body, 40) as body, hidden, created_at
from public.reviews order by id desc limit 50;

-- 원장 인증 신청
select id, academy_id, academy_name, role, email, status, created_at
from public.owner_claims order by id desc;

-- 원장이 입력한 학원 정보
select academy_id, left(notice, 30) as notice, left(intro, 30) as intro, left(parking, 30) as parking, hidden, updated_at
from public.owner_profiles order by updated_at desc;


-- ===== 2) 골라서 지우기 (번호를 바꾸고 맨 앞 -- 를 지운 뒤 실행) =====
-- 리뷰: id 로
-- delete from public.reviews where id in (0, 0);

-- 원장: 학원 번호(academy_id)로. 학원 정보와 인증 신청을 함께 지웁니다.
-- delete from public.owner_profiles where academy_id in ('0');
-- delete from public.owner_claims   where academy_id in ('0');


-- ===== 3) 시험 데이터 전부 지우기 (정식 운영 전, 실제 이용자 글이 없을 때만) =====
-- delete from public.reviews;
-- delete from public.owner_profiles;
-- delete from public.owner_claims;


-- ===== 4) 확인: 남은 개수 =====
select (select count(*) from public.reviews) as reviews,
       (select count(*) from public.owner_claims) as owner_claims,
       (select count(*) from public.owner_profiles) as owner_profiles;

-- 참고: 로그인 계정(메일)까지 지우려면 Authentication → Users 에서 그 메일을 골라 Delete user.
--       계정을 지우면 그 계정의 인증 신청·학원 정보도 함께 지워집니다(on delete cascade).
