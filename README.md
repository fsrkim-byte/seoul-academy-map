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

## 갱신

```bash
NEIS_KEY=... python3 scripts/fetch_neis.py /tmp/raw
python3 scripts/build_data.py /tmp/raw data/all
KAKAO_REST_KEY=... python3 scripts/enrich_seoul.py data/all/academies.json data
python3 scripts/build_site_data.py data/all/academies.json data
```

인증키는 저장소에 넣지 마세요.
