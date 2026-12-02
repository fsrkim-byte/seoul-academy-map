"""공공데이터포털 전국도서관표준데이터(15013109)에서 서울 도서관만 받아 data/raw/libraries.json 에 저장한다."""
import json, sys, time, urllib.parse, urllib.request

BASE = "https://www.data.go.kr/download/"
PK = "15013109"


def get(url, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120) as r:
                return json.load(r)
        except Exception as e:
            print("retry", i, e, file=sys.stderr); time.sleep(2 + 2 * i)
    raise SystemExit("다운로드 실패")


h = get(f"{BASE}columList.json?pk={PK}&ext=CSV")
tv = h["tableVO"]
cols = [c["columCode"] for c in h["columList"]]
names = [c["columNm"] for c in h["columList"]]
print("total", h["totalCount"], names, file=sys.stderr)
recs, page = [], 1
while len(recs) < h["totalCount"]:
    q = urllib.parse.urlencode({"publicDataPk": PK, "svcTableNm": tv["svcTableNm"], "perPage": 10000, "page": page, "totalCount": h["totalCount"],
                                "colNmList": tv["colNmList"]}, doseq=True)
    d = get(f"{BASE}standard.json?{q}")
    rows = d if isinstance(d, list) else d.get("data") or d.get("records") or d.get("list") or []
    if not rows:
        print("keys", list(d)[:10] if isinstance(d, dict) else type(d), file=sys.stderr); break
    recs += rows; page += 1
json.dump({"columns": names, "codes": cols, "rows": recs}, open(sys.argv[1], "w"), ensure_ascii=False)
print("saved", len(recs), file=sys.stderr)
