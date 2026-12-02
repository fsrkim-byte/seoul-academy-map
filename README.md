# 노원 학원 지도

중계동 은행사거리, 노원역, 창동역 반경 700m 안에 있는 학원·교습소를 찾는 지도 사이트입니다. 서울특별시교육청에 개원으로 등록된 곳만 대상으로 합니다.

## 데이터 출처

- **학원 목록**: NEIS 교육정보개방포털 「학원교습소정보」(서울특별시교육청)
- **좌표와 운영 확인**: 카카오 로컬 API
  - 교육청 등록 학원을 카카오맵 장소와 대조합니다.
  - 같은 위치에서 이름이나 전화번호가 일치하는 장소가 있으면 "운영 확인"으로 표시합니다.
- **셔틀·홈페이지·특화 정보**: 이용자가 입력한 내용(`data/notes.json`)

## 파일

- `index.html`: 사이트(단일 페이지, 카카오맵)
- `data/academies.json`, `data/meta.json`: 세 지역 학원 데이터
- `data/all/`: 서울 전체 학원 데이터(원본 정리본)
- `scripts/fetch_neis.py`: NEIS에서 서울 전체 학원을 받습니다. `NEIS_KEY` 필요
- `scripts/build_data.py`: 받은 원본을 `data/all/`로 정리합니다.
- `scripts/kakao_enrich.py`: 좌표를 구하고, 반경 안 학원을 골라, 카카오맵과 대조해 `data/`에 씁니다. 카카오 REST 키 필요

## 갱신

```bash
NEIS_KEY=... python3 scripts/fetch_neis.py /tmp/raw
python3 scripts/build_data.py /tmp/raw data/all
KAKAO_REST_KEY=... python3 scripts/kakao_enrich.py data/all/academies.json data 700
```
