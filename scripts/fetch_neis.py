"""NEIS 학원교습소정보(서울 B10) 전체를 원본 JSON으로 내려받는다.
사용법: NEIS_KEY=... python3 fetch_neis.py OUT_DIR
"""
import json, os, sys, time, urllib.request, urllib.parse

KEY = os.environ["NEIS_KEY"]
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
rows, p = [], 1
while True:
    q = urllib.parse.urlencode({"KEY": KEY, "Type": "json", "pIndex": p, "pSize": 1000, "ATPT_OFCDC_SC_CODE": "B10"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen("https://open.neis.go.kr/hub/acaInsTiInfo?" + q, timeout=90) as r:
                d = json.load(r)
            break
        except Exception as e:
            print("retry", p, e); time.sleep(2 ** attempt)
    if "acaInsTiInfo" not in d:
        break
    head, body = d["acaInsTiInfo"]
    total = head["head"][0]["list_total_count"]
    rows += body["row"]
    print(f"page {p}: {len(rows)}/{total}")
    if len(rows) >= total:
        break
    p += 1
json.dump(rows, open(os.path.join(out, "neis_raw.json"), "w"), ensure_ascii=False)
print("saved", len(rows))
