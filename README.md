# 서울 학원 지도

서울특별시교육청에 개원으로 등록된 학원·교습소(약 25,500곳)를 구·동, 지점 반경, 과목, 학년, 내신 대비 학교로 찾는 지도 사이트입니다.

## 데이터 출처

- **학원 목록**: NEIS 교육정보개방포털 「학원교습소정보」(서울특별시교육청)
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
- `scripts/build_schedule.py`: 학교별 학사일정(방학·시험·휴업일)을 `data/schedule/<구>.json`으로 만듭니다. 한 달에 한 번쯤 다시 돌립니다. `NEIS_KEY` 필요
- `scripts/build_safety.py`: 공공데이터포털 「전국어린이보호구역표준데이터」 CSV(직접 내려받기)로 `data/safety.json`을 만듭니다. 이 파일이 있으면 도보 경로에 보호구역 수가 표시됩니다.
- `supabase/003`~`007_*.sql`: 위키 칸(이용요금·영업시간·수업 시간·상담 체크리스트), 리뷰 키워드·신뢰도, 동네 질문(Q&A). 번호 순서대로 SQL Editor에서 실행합니다.

## 갱신

```bash
NEIS_KEY=... python3 scripts/fetch_neis.py /tmp/raw
python3 scripts/build_data.py /tmp/raw data/all
KAKAO_REST_KEY=... python3 scripts/enrich_seoul.py data/all/academies.json data
python3 scripts/build_site_data.py data/all/academies.json data
KAKAO_REST_KEY=... python3 scripts/collect_places.py data/raw && python3 scripts/build_places.py data
NEIS_KEY=... KAKAO_REST_KEY=... python3 scripts/build_schools.py data
NEIS_KEY=... python3 scripts/build_schedule.py data
```

인증키는 저장소에 넣지 마세요.

## 배포
- **GitHub Pages**: `main`에 푸시하면 https://fsrkim-byte.github.io/seoul-academy-map/ 에 자동 반영됩니다.
- **Vercel**: Create New → Project → 이 저장소 Import → Framework Preset **Other**, Build Command·Output Directory 비움 → Deploy. 이후 `main` 푸시마다 자동 배포됩니다.
- 새 주소에서 지도가 뜨려면 카카오 개발자 콘솔 → 앱 → 플랫폼 키 → **JavaScript 키** → **JavaScript SDK 도메인**에 그 주소(`https://…vercel.app`)를 추가해야 합니다.
- 공유 링크(학원·비교함·시간표)는 지금 열린 사이트 주소로 만들어집니다(claude.ai·로컬에서는 GitHub Pages 주소).
