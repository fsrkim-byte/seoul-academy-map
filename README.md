# 아이안심맵 — 서울 학원·교습소 지도

서울특별시교육청에 개원으로 등록된 학원·교습소(약 25,500곳)를 구·동, 지점 반경, 과목, 학년, 내신 대비 학교로 찾는 지도 사이트입니다.

## 데이터 출처

- **학원 목록**: NEIS 교육정보개방포털 「학원교습소정보」(서울특별시교육청)
- **반별 교습비·수업 시간·차량비·강사 수**: 서울시교육청 「학원·교습소 교습비 등 정보공개」(학원법 제15조의5, 매년 1월 1일 기준 엑셀, [게시판](https://buseo.sen.go.kr/buseo/bu14/user/bbs/BD_selectBbsList.do?q_bbsSn=1328), 공공데이터포털 3044370)
  - 학원 ID가 없어 학원명·도로명 주소(필요하면 전화·호수)로 맞춥니다. 약 94%가 매칭됩니다.
  - NEIS 수강료가 비어 있는 학원은 이 자료의 1개월 반 교습비로 채우고, 학년이 비어 있으면 반 이름(초등·중등·고등)으로 채웁니다.
  - 설립자·교습자 성명 칸은 읽지 않습니다.
- **좌표와 운영 확인**: 카카오 로컬 API
  - 교육청 등록 학원을 카카오맵 장소와 대조합니다.
  - 같은 위치에서 이름이나 전화번호가 일치하는 장소가 있으면 "운영 확인"으로 표시합니다.
- **학교 목록**(내신 대비 학교 자동완성): NEIS 「학교기본정보」 서울 중·고등학교
- **셔틀·내신 대비 학교·홈페이지·특화 정보와 리뷰**: 이용자가 닉네임으로 입력하는 위키(Supabase)
  - 공식 자료에는 이 정보가 없습니다.
  - 고칠 때마다 새 판이 쌓여 이력이 남고, 이력에서 예전 판으로 되돌릴 수 있습니다.
  - 리뷰는 별점(1~5)과 내용으로 쓰고, 신고가 3번 쌓이면 자동으로 숨겨집니다.
  - 도배 방지: 같은 학원에 1분 안에 편집 5번, 리뷰 2번까지 받습니다.
  - 테이블·권한·신고 함수는 `supabase/schema.sql`에 있습니다. Supabase SQL Editor에서 실행합니다.
  - 사이트의 `SB_URL`, `SB_KEY`에는 Publishable 키만 넣습니다.

## 파일

- `index.html`: 사이트(단일 페이지, 카카오맵). 고른 구의 파일만 불러옵니다.
- `ph.js`: PostHog 방문자 행동 분석(페이지뷰·클릭·세션 리플레이). `POSTHOG_KEY`에 프로젝트 키(phc_…)를 넣으면 운영 주소에서만 켜집니다. 리플레이에서 입력값은 가립니다. `index.html`과 `p/` 정적 페이지가 불러오고, 관리 페이지(`admin.html`)는 기록하지 않습니다. 사이트 이벤트: `route_open` `reviews_open` `review_submit` `wiki_edit_open` `wiki_save` `compare_open` `report_open` `share` `timetable_open` `refund_calc_open` `fee_report_open` `qna_open` `kids_open` `region_open` `place_view`
- `data/gu/<구>.json`: 구별 학원 데이터. 컬럼 순서는 `data/meta.json`의 `columns`
- `data/meta.json`: 구별 건수·동 목록·중심 좌표, 바로가기 지점
- `data/schools.json`: 서울 중·고등학교 목록
- `data/all/`: 서울 전체 학원 원본 정리본
- `scripts/fetch_neis.py`, `scripts/build_data.py`: NEIS에서 받아 `data/all/`로 정리합니다. `NEIS_KEY` 필요
- `scripts/enrich_seoul.py`: 좌표 변환과 카카오맵 대조를 해서 캐시(`data/cache_*.json`)를 채웁니다.
  - 카카오 REST 키가 필요합니다.
  - 중간에 끊겨도 다시 실행하면 이어서 합니다.
  - 하루 호출 한도에 걸리면 종료 코드 2로 멈춥니다.
- `scripts/build_site_data.py`: 캐시로 `data/gu/`와 `data/meta.json`을 만듭니다.
- `scripts/collect_places.py`, `scripts/build_places.py`: 도서관·스터디카페·돌봄(지역아동센터·우리동네키움센터)·청소년시설을 카카오 장소 검색으로 모아 `data/places/`를 만듭니다.
- `scripts/build_schools.py`: 서울 초·중·고 위치(`data/schools_geo.json`, 우리 아이 학교 → 학원 동선용). `NEIS_KEY`, `KAKAO_REST_KEY` 필요
- `scripts/build_schedule.py`: 학교별 학사일정(방학·시험·휴업일)을 `data/schedule/<구>.json`으로 만듭니다. GitHub Actions가 매달 1일 자동으로 돌립니다(아래 「학사일정 자동 갱신」). 받아오지 못한 학교는 기존 일정을 남기고, 실패가 20%를 넘으면 파일을 바꾸지 않습니다. `NEIS_KEY` 필요
- `scripts/build_fees.py`: 교습비 정보공개 엑셀로 `data/fees/<구>.json`(반별 교습비 표, 학원 상세를 열 때 불러옴)을 만들고, `data/gu`의 빈 수강료·학년 칸을 채웁니다. `--fetch DIR`로 게시판에서 가장 최근 파일을 받습니다. `pip install xlrd` 필요. GitHub Actions가 매년 2월·3월 10일에 자동으로 돌립니다(`.github/workflows/fees.yml`).
- `scripts/build_report.py`: 동네 리포트용. `data/fees`의 1개월 반으로 학원별 시간당 교습비 중간값(`ph` 칸)을 `data/gu`에 넣고, 서울 전체 과목×학년대 중간값(`phSeoul`)을 `data/meta.json`에 넣습니다. `build_fees.py` 다음에 실행(GitHub Actions도 같은 순서).
- `scripts/build_pages.py`: 검색엔진용 동·과목별 정적 페이지(`p/구/index.html`, `p/구/동.html`, `p/구/과목.html`, `p/구/동-과목.html`(학원 8곳 이상))와 `sitemap.xml`·`robots.txt`. `build_report.py` 다음에 실행(GitHub Actions 교습비·동네 학교 갱신 때도 다시 만듭니다). 주소는 `index.html`의 `PUBLIC_URL`(GitHub Pages)을 대표 주소(canonical)로 씁니다. 각 페이지의 「지도에서 보기」는 `index.html?g=구&d=동&s=과목`으로 엽니다.
- `scripts/build_schoolinfo.py`: 동네 리포트의 「동네 학교」. 학교알리미 공시정보 Open API(학교기본정보·학교 현황)로 서울 초·중·고의 위치, 학생 수, 학급당 학생 수를 받아 `data/schoolinfo.json`을 만듭니다. 인증키는 GitHub 비밀값 `SCHOOLINFO_KEY`로만 쓰고, `.github/workflows/schoolinfo.yml`이 6월·10월에 다시 받습니다. 학업성취도·졸업생 진로는 Open API로 서울 자료가 나오지 않아 학교알리미 링크로 안내합니다.
- `scripts/build_safety.py`: 공공데이터포털 「전국어린이보호구역표준데이터」 CSV(직접 내려받기)로 `data/safety.json`을 만듭니다. 이 파일이 있으면 도보 경로에 보호구역 수가 표시됩니다.
- `supabase/003`~`007_*.sql`: 위키 칸(이용요금·영업시간·수업 시간·상담 체크리스트), 리뷰 키워드·신뢰도, 동네 질문(Q&A).
- `supabase/008_shuttle_votes.sql`: 셔틀 한 번 탭 제보. 기기마다 학원 하나에 한 표, 원본 표는 비공개이고 학원별 집계(`shuttle_stats`)만 공개합니다. 같은 답이 3명 이상이고 반대 답의 2배를 넘으면 셔틀 표시·필터에 반영됩니다(위키에 '운행 안 함'이 있으면 위키 우선).
- `supabase/009_owner.sql`, `supabase/admin_owner.sql`: 학원 원장 직접 등록(신청·승인·학원 제공 정보)과 운영자용 승인 쿼리
- `supabase/011_owner_parking.sql`: 학원 제공 정보에 「주차 안내」 칸(예: 건물 지하 1시간 무료)
- `supabase/013_owner_more.sql`: 학원 제공 정보에 「강사 소개」「반 정원」「일정(모집·레벨테스트·설명회·개강)」 칸. 실행 전에는 사이트가 이 칸을 숨기고 나머지만 저장합니다
- `supabase/012_admin.sql`, `admin.html`: 운영자 관리 페이지(원장 인증 승인·거절·삭제, 학원 정보 숨김·삭제, 리뷰·동네 질문 숨김·삭제). 아래 「운영자 관리 페이지」 참고
- `supabase/admin_cleanup.sql`: 시험 데이터를 SQL Editor에서 직접 지울 때 쓰는 쿼리(관리 페이지로도 할 수 있음)
- `scripts/build_parking.py`: 공공데이터포털 「전국주차장정보표준데이터」(인증키 없이 내려받기)로 `data/parking/<구>.json`(요금·운영 시간·면수)을 만듭니다. `python3 scripts/build_parking.py data --fetch`
- `supabase/010_owner_notify.sql`(선택): 원장 인증 신청이 들어오면 운영자에게 메일 알림(pg_net + Resend 메일 API, 키·받는 주소는 Vault)
- `supabase/all_003_to_007.sql`: 003~007을 한 파일로 합친 것(`python3 scripts/concat_sql.py`로 생성). 여러 번 실행해도 됩니다.
- `supabase/check.sql`: 설치 확인용 읽기 전용 쿼리. 항목마다 ✓/✗와 필요한 파일을 보여 줍니다.

## Supabase SQL 실행 순서
1. (처음 한 번) `schema.sql` → `002_review_edit.sql`
2. `all_003_to_007.sql` 전체를 SQL Editor에 붙여넣고 Run
3. `008_shuttle_votes.sql`(셔틀 한 번 탭 제보)을 붙여넣고 Run
4. `009_owner.sql`(학원 원장 직접 등록)을 붙여넣고 Run
5. (선택) `010_owner_notify.sql`(원장 신청 메일 알림)을 붙여넣고 Run — 아래 「신청 알림 메일」 참고
6. `011_owner_parking.sql`(원장 주차 안내 칸)을 붙여넣고 Run
6-1. `012_admin.sql`(운영자 관리 페이지)을 붙여넣고 Run
6-2. `013_owner_more.sql`(원장 강사·정원·일정 칸)을 붙여넣고 Run
7. `check.sql`을 Run 해서 1~16번과 18번이 ✓인지 확인(17번은 010을 실행했을 때만 ✓). ✗가 있으면 오른쪽 '필요한 파일'을 다시 실행

## 학원 원장 직접 등록 (이메일 로그인 + 운영자 승인)
1. 원장이 학원 상세 「🏫 원장님이세요?」 → 이메일 입력 → 메일의 로그인 링크를 누름
2. 사이트로 돌아오면 인증 신청(직책·메모). 이메일은 로그인 정보에서 자동으로 채워집니다.
3. 운영자가 관리 페이지(`admin.html`)의 「원장 인증」 탭에서 대기 신청을 보고, **사이트에 나온 교육청 등록 전화번호로** 전화해 확인한 뒤 「승인」(SQL로 하려면 `supabase/admin_owner.sql`)
4. 승인된 원장은 같은 창에서 공지·소개·셔틀(노선)·교습비 안내·시간표·상담 전화·홈페이지를 고칩니다. 사이트에는 「🏫 학원 제공 정보 · 원장 인증」으로 보이고, 셔틀 표시는 위키·제보보다 학원 정보가 우선합니다.

Supabase 대시보드에서 한 번 설정이 필요합니다.
- **Authentication → URL Configuration**
  - Site URL: `https://fsrkim-byte.github.io/seoul-academy-map/`
  - Redirect URLs에 추가: `https://fsrkim-byte.github.io/seoul-academy-map/**`, Vercel 주소도 쓰면 `https://<프로젝트>.vercel.app/**`
- **Authentication → Emails → SMTP Settings**: 기본 메일 발송은 프로젝트 팀원 주소로만, 시간당 몇 통만 보내집니다. 실제 원장에게 보내려면 외부 SMTP를 연결하세요. 도메인이 없으면 Gmail SMTP(`smtp.gmail.com`, 465, 앱 비밀번호)가 간단합니다. Resend는 도메인 인증 없이는 가입 메일로만 보낼 수 있고, 링크를 추적 주소(`resend-clicks.com`)로 바꿔 회사망에서 막힐 수 있습니다.
- **Authentication → Emails → Templates**: 「Magic Link」와 「Confirm signup」 두 곳에 `supabase/email/login_mail.html` 내용을 붙여 넣고 제목을 「아이안심맵 로그인 링크」로 바꿉니다. 관리 페이지로 돌아가는 링크면 관리자용, 아니면 원장용 안내가 나갑니다(운영·개발 프로젝트 모두).

### 신청 알림 메일 (선택, `010_owner_notify.sql`)
신청이 들어오면 DB가 Resend 메일 API로 운영자에게 학원·직책·메모와 승인/거절 SQL이 적힌 메일을 보냅니다(링크 없음). 알림이 실패해도 신청은 정상 저장됩니다. 시간당 20통까지만 보냅니다.
1. Resend → API Keys에서 키(Sending access)를 만듭니다.
2. Supabase **Vault**(Integrations 또는 Project Settings 안)에 비밀 두 개를 넣습니다: `owner_notify_resend_key`(Resend 키), `owner_notify_to`(받을 메일). 도메인 인증 없이 쓰면 받을 메일은 Resend 가입 메일이어야 합니다.
3. `010_owner_notify.sql`을 Run. 파일 맨 아래 주석의 「시험 발송」으로 바로 확인할 수 있습니다.

문의처는 `index.html`의 `CONTACT_URL`(기본: 이 저장소의 GitHub Issues)을 카카오톡 채널·구글 폼 주소 등으로 바꿀 수 있습니다.

## 주변 주차장
학원·장소 상세의 「🅿️ 주변 주차장」은 카카오 장소 검색(주차장, 반경 300m·500m·1km)으로 목록을 만들고, 같은 주차장이 `data/parking`(전국주차장정보표준데이터, 서울 공영 위주)에 있으면 1시간 예상 요금·오늘 운영 시간·면수·월정기권을 붙입니다. 학원이 어린이보호구역 안이면 주정차 주의를, 원장이 「주차 안내」를 적었으면 맨 위에 보여 줍니다. 예약은 외부 예약 API가 없어 연결하지 않고, 카카오맵 길안내·상세 링크로 넘깁니다.

**실시간 빈자리(선택)**: 서울 열린데이터광장 「서울시 공영주차장 안내 정보」(GetParkingInfo)를 Supabase 함수 `parking-live`로 중계해 「🟢 12면 남음 · 14:05 기준」을 붙입니다(3분 캐시, 30분 넘은 정보는 「오래된 정보」 표시).
1. Supabase → Edge Functions → Secrets 에 `SEOUL_KEY`(열린데이터광장 인증키)
2. Edge Functions → Deploy a new function → 이름 `parking-live` → `supabase/functions/parking-live/index.ts` 붙여넣고 배포, 함수 설정에서 **Verify JWT 끄기**
함수가 없거나 키가 틀려도 주차장 목록은 그대로 나옵니다.

## 블로그 후기 모아보기
학원 상세의 「📝 블로그 후기」에서 버튼을 누르면 카카오(다음) 블로그 검색으로 학원 이름과 동이 들어간 글을 최대 12개 모읍니다. 제목·요약에 학원 이름이 있는 글만 남기고, 요약에 「소정의 원고료」「협찬」「제공받아」「체험단」 같은 문구가 보이면 「광고·협찬 문구」로, 블로그 이름에 학원 이름이 있으면 「학원 블로그」로 표시합니다. 글 본문은 가져오지 않습니다.
1. Supabase → Edge Functions → Secrets 에 `KAKAO_REST_KEY`가 있는지 확인(자동차 길찾기 `car-route`와 같은 키)
2. Edge Functions → 새 함수 이름 `blog` 에 `supabase/functions/blog/index.ts` 붙여넣고 배포, **Verify JWT 끄기**
함수가 없으면 「블로그 후기는 아직 준비 중이에요」가 나오고 나머지 기능은 그대로입니다. 같은 검색은 하루 동안 함수 안에 저장해 다시 씁니다.

## 책 찾기 (도서관 정보나루)
헤더의 「📚 책 찾기」와 도서관 상세의 「📚 이 도서관에서 책 찾기」. 책을 검색하면 서울에서 그 책이 있는 도서관을 가까운 순으로 보여 주고, 대출 가능 여부(전날 기준)를 확인합니다. 예약은 각 도서관 홈페이지로 연결합니다(회원 로그인이 필요해 사이트 안에서는 하지 않습니다).
1. data4library.kr 마이페이지에서 인증키 발급(서버 IP는 비워 두면 하루 500건)
2. Supabase 대시보드 → Edge Functions → Secrets 에 `DATA4LIB_KEY` 추가
3. Edge Functions → 새 함수 이름 `library` 에 `supabase/functions/library/index.ts` 내용을 붙여넣고 배포, **Verify JWT 끄기**
4. (선택) Secrets 에 `DATA4LIB_DAILY`(함수가 하루에 보낼 최대 호출 수, 기본 450)
함수가 없거나 키가 없으면 사이트는 "준비 중" 안내만 보여 줍니다. 호출을 아끼려고 같은 요청은 함수에 12시간(대출 가능은 3시간) 저장하고, 대출 가능 여부는 보던 도서관과 가까운 2곳만 자동으로 확인합니다.

## 어린이보호구역 실제 범위 (경찰청 보호구역 현황)
공공데이터포털 「경찰청_전국 보호구역 현황」(15142010)의 지정 구역 형상을 `data/zones.json`으로 받아, 지도에는 그 모양(면·선)으로 그리고 도보 경로는 구역 경계 15m 안을 지나면 셉니다. 형상이 없는 곳만 「전국어린이보호구역표준데이터」 시설 위치 기준 반경 300m 원으로 어림합니다(라벨에 "어림").
1. data.go.kr에서 「경찰청_전국 보호구역 현황」 활용신청
2. 저장소 Settings → Secrets and variables → Actions → New repository secret: 이름 `DATAGO_KEY`, 값은 마이페이지의 일반 인증키(**Decoding**)
3. Actions → 「어린이보호구역 갱신」 → Run workflow (이후 매월 4일 자동)
`data/zones_probe.json`에는 구별 건수·형상 종류·좌표계·표본 앞부분이 남습니다(키 없음). 받기에 실패한 구는 이전 데이터를 유지합니다. 로컬 실행: `DATAGO_KEY=... python3 scripts/build_zones.py data` (TM 좌표면 `pip install pyproj`).

## 갱신

```bash
NEIS_KEY=... python3 scripts/fetch_neis.py /tmp/raw
python3 scripts/build_data.py /tmp/raw data/all
KAKAO_REST_KEY=... python3 scripts/enrich_seoul.py data/all/academies.json data
python3 scripts/build_site_data.py data/all/academies.json data
KAKAO_REST_KEY=... python3 scripts/collect_places.py data/raw && python3 scripts/build_places.py data
NEIS_KEY=... KAKAO_REST_KEY=... python3 scripts/build_schools.py data
NEIS_KEY=... python3 scripts/build_schedule.py data
python3 scripts/build_fees.py --fetch /tmp/fees && python3 scripts/build_fees.py /tmp/fees data   # build_site_data 다음에 다시 실행
python3 scripts/build_report.py data   # build_fees 다음에
```

인증키는 저장소에 넣지 마세요.

## 학사일정 자동 갱신 (GitHub Actions)
- `.github/workflows/schedule.yml`이 매달 1일 한국 시각 12:17에 학사일정을 다시 받아, 바뀐 게 있으면 `data/schedule`을 커밋합니다(커밋되면 사이트도 자동 재배포).
- 준비: 저장소 **Settings → Secrets and variables → Actions → New repository secret**, 이름 `NEIS_KEY`, 값에 NEIS 인증키. 키가 없으면 경고만 남기고 아무것도 바꾸지 않습니다.
- 바로 돌리기: **Actions** 탭 → 「학사일정 자동 갱신」 → **Run workflow**.

## 배포
- **GitHub Pages**: `main`에 푸시하면 https://fsrkim-byte.github.io/seoul-academy-map/ 에 자동 반영됩니다.
- **Vercel**: Create New → Project → 이 저장소 Import → Framework Preset **Other**, Build Command·Output Directory 비움 → Deploy. 이후 `main` 푸시마다 자동 배포됩니다.
- 새 주소에서 지도가 뜨려면 카카오 개발자 콘솔 → 앱 → 플랫폼 키 → **JavaScript 키** → **JavaScript SDK 도메인**에 그 주소(`https://…vercel.app`)를 추가해야 합니다.
- 공유 링크(학원·비교함·시간표)는 지금 열린 사이트 주소로 만들어집니다(claude.ai·로컬에서는 GitHub Pages 주소).

## 운영자 관리 페이지 (`admin.html`)
주소: `https://fsrkim-byte.github.io/seoul-academy-map/admin.html` (사이트에는 링크가 없고, 검색 엔진에도 안 나오게 해 두었습니다)
- 탭: **원장 인증**(대기·승인·거절·승인 취소·삭제), **학원 정보**(숨기기·삭제), **리뷰**(검색, 숨기기, 하나씩·여러 개 골라 삭제), **동네 질문**(같은 방식)
- 로그인은 메일 링크입니다. 운영자로 등록된 계정만 관리 기능을 쓸 수 있고, 권한 확인은 DB(`012_admin.sql`의 함수)에서 합니다.

처음 한 번 설정:
1. SQL Editor에서 `supabase/012_admin.sql` 실행
2. `admin.html`을 열어 본인 메일로 로그인(메일의 링크를 같은 브라우저에서 누름)
3. 화면에 나오는 등록 쿼리를 SQL Editor에서 실행(본인 메일이 들어간 `insert into public.admins …`). 메일 주소는 저장소에 적지 마세요.
4. 관리 페이지를 새로 고침

운영자를 빼려면: `delete from public.admins where user_id = (select id from auth.users where email = '메일');`

## 운영·개발 분리
- **운영:** `main` 가지. GitHub Pages(fsrkim-byte.github.io/seoul-academy-map)·Vercel(seoul-academy-map.vercel.app)에 자동 배포되고, Supabase 운영 프로젝트(`seoul-academy_map`)를 씁니다.
- **개발:** `dev` 가지. Vercel 미리보기 주소 `seoul-academy-map-git-dev-jaekeun1.vercel.app`(Vercel 로그인 필요)에 자동 배포되고, Supabase 개발 프로젝트(`seoul-academy-map-dev`)를 씁니다. 화면 왼쪽 아래에 「개발용」 표시가 나옵니다.
- 어느 DB를 쓸지는 접속한 주소로 정합니다(`index.html`·`admin.html`의 `PROD_HOSTS`). 운영 주소 목록에 없는 `*.vercel.app` 주소와 내 컴퓨터(localhost)는 개발 DB, 그 밖의 주소는 운영 DB입니다. 새 운영 도메인을 붙이면 `PROD_HOSTS`에 넣어 주세요.
- 순서: `dev`에 올려 미리보기 주소에서 확인 → `main`에 합쳐 운영 배포.
- 데이터 갱신 작업(GitHub Actions)은 `main`에서만 돕니다.
- 개발 프로젝트에도 함수(blog·library·car-route·parking-live)와 Secrets(`KAKAO_REST_KEY`, `DATA4LIB_KEY`, `SEOUL_KEY`)가 필요합니다. 카카오 개발자 콘솔에는 미리보기 주소를 사이트 도메인으로 등록합니다.
