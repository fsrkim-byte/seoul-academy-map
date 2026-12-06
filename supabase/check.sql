-- 설치 확인: SQL Editor 에 붙여넣고 Run 하면 항목별로 ✓ / ✗ 가 나옵니다. 아무것도 바꾸지 않는 읽기 전용 쿼리입니다.
-- ✗ 가 있으면 오른쪽 '필요한 파일'(003~007은 all_003_to_007.sql 하나로 대신)을 다시 실행하세요.
with col(t, c) as (select table_name::text, column_name::text from information_schema.columns where table_schema = 'public'),
fn(n) as (select p.proname::text from pg_proc p join pg_namespace s on s.oid = p.pronamespace where s.nspname = 'public'),
chk(순서, 항목, 통과, 필요한_파일) as (values
  (1,  '위키: 이용요금·영업시간 칸',        (select count(*) = 2 from col where t = 'wiki_edits' and c in ('price', 'hours')),            '003'),
  (2,  '위키: 수업 시간 칸',               exists (select 1 from col where t = 'wiki_edits' and c = 'lesson'),                          '004'),
  (3,  '위키: 상담 체크리스트 칸',          exists (select 1 from col where t = 'wiki_edits' and c = 'extra'),                           '005'),
  (4,  '위키 보기(wiki_current)에 새 칸',   (select count(*) = 4 from col where t = 'wiki_current' and c in ('price', 'hours', 'lesson', 'extra')), '005'),
  (5,  '리뷰: 키워드·기간·수강 경험 칸',     (select count(*) = 3 from col where t = 'reviews' and c in ('tags', 'period', 'attended')),   '006'),
  (6,  '리뷰 통계: 가중 평균·키워드 집계',    (select count(*) = 3 from col where t = 'review_stats' and c in ('raw_avg', 'tags', 'attended_n')), '006'),
  (7,  '리뷰 수정 함수(update_review2)',    exists (select 1 from fn where n = 'update_review2'),                                       '006'),
  (8,  '동네 질문 표(qna)',                 to_regclass('public.qna') is not null,                                                     '007'),
  (9,  '동네 질문 보안(RLS) 켜짐',           coalesce((select relrowsecurity from pg_class where oid = to_regclass('public.qna')), false), '007'),
  (10, '동네 질문 신고·삭제 함수',           (select count(distinct n) = 2 from fn where n in ('report_qna', 'delete_qna')),             '007'),
  (11, '동네 질문 열쇠 칸은 못 읽게 막힘',    to_regclass('public.qna') is not null and not has_column_privilege('anon', 'public.qna', 'edit_token', 'select'), '007'),
  (12, '방문자가 위키·리뷰 통계를 읽을 수 있음', has_table_privilege('anon', 'public.wiki_current', 'select') and has_table_privilege('anon', 'public.review_stats', 'select'), '005·006'),
  (13, '셔틀 제보 집계(shuttle_stats)·함수',  to_regclass('public.shuttle_stats') is not null and exists (select 1 from fn where n = 'vote_shuttle') and has_table_privilege('anon', 'public.shuttle_stats', 'select'), '008'),
  (14, '셔틀 제보 원본 표는 못 읽게 막힘',     to_regclass('public.shuttle_votes') is not null and not has_table_privilege('anon', 'public.shuttle_votes', 'select'), '008'),
  (15, '원장 등록: 신청·학원 제공 정보 표',     to_regclass('public.owner_claims') is not null and to_regclass('public.owner_profiles') is not null and exists (select 1 from fn where n = 'is_owned'), '009'),
  (16, '원장 신청 목록은 방문자가 못 읽음',     to_regclass('public.owner_claims') is not null and not has_table_privilege('anon', 'public.owner_claims', 'select') and coalesce((select relrowsecurity from pg_class where oid = to_regclass('public.owner_profiles')), false), '009'),
  (17, '원장 신청 메일 알림(선택)',          exists (select 1 from pg_trigger where tgname = 'owner_claims_notify') and exists (select 1 from pg_extension where extname = 'pg_net'), '010'),
  (18, '학원 제공 정보: 주차 안내 칸',        exists (select 1 from col where t = 'owner_profiles' and c = 'parking') and has_column_privilege('anon', 'public.owner_profiles', 'parking', 'select'), '011')
)
select 순서, case when 통과 then '✓' else '✗' end as 결과, 항목, case when 통과 then '' else 필요한_파일 end as 필요한_파일 from chk order by 순서;
