"""어린이보호구역(서울)을 사이트용 파일로 만든다.
입력: 공공데이터포털 「전국어린이보호구역표준데이터」 CSV (직접 내려받아 경로를 넘긴다. 인코딩 CP949/UTF-8 모두 가능)
사용법: python3 scripts/build_safety.py 내려받은파일.csv data
결과: data/safety.json  [[위도, 경도, 대상시설명, 시설종류, CCTV대수], ...]  (서울만)
"""
import csv, io, json, os, sys

src, out_dir = sys.argv[1], sys.argv[2]
raw = open(src, "rb").read()
for enc in ("utf-8-sig", "cp949", "euc-kr"):
    try:
        text = raw.decode(enc)
        break
    except UnicodeDecodeError:
        continue
rows = list(csv.DictReader(io.StringIO(text)))


def col(r, *keys):
    for k in r:
        if k and any(x in k for x in keys):
            return (r[k] or "").strip()
    return ""


out = []
for r in rows:
    addr = col(r, "도로명주소") or col(r, "지번주소")
    if not addr.startswith("서울"):
        continue
    if col(r, "어린이보호구역지정여부") == "N":   # 지정 해제된 곳은 뺀다
        continue
    try:
        la, lo = float(col(r, "위도")), float(col(r, "경도"))
    except ValueError:
        continue
    if not (37.4 < la < 37.72 and 126.76 < lo < 127.19):
        continue
    try:
        cctv = int(float(col(r, "CCTV설치대수") or 0))
    except ValueError:
        cctv = 0
    out.append([round(la, 6), round(lo, 6), col(r, "대상시설명"), col(r, "시설종류"), cctv])
json.dump(out, open(os.path.join(out_dir, "safety.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("서울 어린이보호구역", len(out), "곳")
