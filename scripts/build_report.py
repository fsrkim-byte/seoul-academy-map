#!/usr/bin/env python3
"""동네 리포트용 시간당 교습비.

data/fees/<구>.json 의 1개월 반([반 이름, 총교습비, 총교습시간(분), 개월, 정원])으로
학원마다 시간당 교습비 중간값을 구해 data/gu/<구>.json 각 줄 끝(ph 칸)에 넣고,
data/meta.json 에 columns 의 'ph' 와 서울 전체 과목×학년대 중간값(phSeoul)을 넣는다.
build_site_data.py·build_fees.py 다음에 실행. 여러 번 실행해도 결과가 같다.

    python3 scripts/build_report.py data
"""
import glob
import json
import os
import statistics
import sys

PH_MIN, PH_MAX, MIN_N = 3000, 200000, 5
BANDS = {"초등저": "초등", "초등고": "초등", "중등": "중등", "고등": "고등"}
COL = 19   # columns: id … checked(18), ph(19)


def hourly(rec):
    v = []
    for c in (rec or {}).get("c", []):
        tot, mins, mon = c[1], c[2], c[3]
        if mon == 1.0 and mins > 0:
            ph = tot / (mins / 60)
            if PH_MIN <= ph <= PH_MAX:
                v.append(ph)
    return int(round(statistics.median(v) / 100) * 100) if v else 0


def main(data):
    meta_p = os.path.join(data, "meta.json")
    meta = json.load(open(meta_p, encoding="utf-8"))
    cols = meta["columns"]
    if cols[COL:] != ["ph"]:
        assert len(cols) == COL, f"예상과 다른 칸: {cols}"
        cols.append("ph")
    groups, have, total = {}, 0, 0
    for p in sorted(glob.glob(os.path.join(data, "gu", "*.json"))):
        g = os.path.basename(p)[:-5]
        fp = os.path.join(data, "fees", g + ".json")
        fees = json.load(open(fp, encoding="utf-8")) if os.path.exists(fp) else {}
        rows = json.load(open(p, encoding="utf-8"))
        for r in rows:
            ph = hourly(fees.get(r[0]))
            del r[COL:]
            r.append(ph)
            total += 1
            if not ph:
                continue
            have += 1
            for s in set(r[13]) - {"독서실"}:
                for b in {BANDS[x] for x in r[14] if x in BANDS}:
                    groups.setdefault(f"{s}|{b}", []).append(ph)
        with open(p, "w", encoding="utf-8") as f:
            f.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n]\n")
    meta["phSeoul"] = {k: [int(round(statistics.median(v) / 100) * 100), len(v)]
                       for k, v in sorted(groups.items()) if len(v) >= MIN_N}
    with open(meta_p, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    print(f"시간당 교습비 {have}/{total}곳 · 서울 과목×학년대 {len(meta['phSeoul'])}칸")
    for k in ("수학|초등", "수학|중등", "수학|고등", "영어|초등", "영어|중등", "영어|고등"):
        print(" ", k, meta["phSeoul"].get(k))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data")
