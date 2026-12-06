"""서울 주차장(공영·민영)을 구별 파일로 만든다. 학원 상세 「🅿️ 주변 주차장」에서 요금·운영 시간을 보여 줄 때 쓴다.

출처: 공공데이터포털 「전국주차장정보표준데이터」(15012896). 인증키 없이 받는 표준데이터 내려받기를 쓴다.
사용법:
  python3 scripts/build_parking.py data --fetch   # 내려받아 data/raw/parking_all.json 에 저장한 뒤 만들기
  python3 scripts/build_parking.py data           # 저장해 둔 파일로 다시 만들기
결과: data/parking/<구>.json  [{n,se,ty,ll,a,c,d,h,f,b,u,dy,m,p,x,t}]   (빈 칸은 뺀다)
      data/parking/summary.json {v, n, gu:{구: 수}}
"""
import json, os, re, sys, time, urllib.parse, urllib.request

D = sys.argv[1]
RAW = os.path.join(D, "raw", "parking_all.json")
PK = "15012896"
BASE = "https://www.data.go.kr/download/"


def get(url, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=180) as r:
                return json.load(r)
        except Exception as e:
            print("retry", i, e, file=sys.stderr)
            time.sleep(2 + 2 * i)
    raise SystemExit("다운로드 실패")


def fetch():
    h = get(f"{BASE}columList.json?pk={PK}&ext=CSV")
    tv, total = h["tableVO"], h["totalCount"]
    names = [c["columNm"] for c in h["columList"]]
    recs, page = [], 1
    while len(recs) < total:
        q = urllib.parse.urlencode({"publicDataPk": PK, "svcTableNm": tv["svcTableNm"], "perPage": 10000, "page": page,
                                    "totalCount": total, "colNmList": tv["colNmList"]}, doseq=True)
        d = get(f"{BASE}standard.json?{q}")
        rows = d if isinstance(d, list) else d.get("data") or d.get("records") or d.get("list") or []
        if not rows:
            print("빈 페이지", page, list(d)[:10] if isinstance(d, dict) else type(d), file=sys.stderr)
            break
        recs += rows
        page += 1
    seoul = [r for r in recs if str(r.get("RDNMADR") or r.get("LNMADR") or "").startswith("서울")]
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    json.dump({"columns": names, "total": total, "rows": seoul}, open(RAW, "w"), ensure_ascii=False)
    print(f"전국 {len(recs)} 중 서울 {len(seoul)} 저장", file=sys.stderr)


if "--fetch" in sys.argv:
    fetch()
src = json.load(open(RAW))
rows = src["rows"]


def num(v):
    try:
        f = float(str(v).replace(",", "").strip())
        return int(f) if f == int(f) else f
    except Exception:
        return None


def hm(v):   # '0900' '09:00' '9:0' → '09:00'
    s = re.sub(r"\D", "", str(v or ""))
    if not s:
        return ""
    s = s.zfill(4)[-4:]
    return f"{s[:2]}:{s[2:]}"


def span(a, b):
    a, b = hm(a), hm(b)
    if not a or not b:
        return ""
    if a == "00:00" and b in ("00:00", "23:59", "24:00"):
        return "24시간"
    return f"{a}~{b}"


out, seen = {}, set()
for r in rows:
    addr = (r.get("RDNMADR") or r.get("LNMADR") or "").strip()
    m = re.match(r"서울(?:특별시)?\s+(\S+구)\s*(.*)", addr)
    if not m:
        continue
    gu = m.group(1)
    la, lo = num(r.get("LATITUDE")), num(r.get("LONGITUDE"))
    if not (la and lo and 37.4 < la < 37.72 and 126.75 < lo < 127.2):
        continue
    name = (r.get("PRKPLCE_NM") or "").strip()
    key = (name, round(la, 4), round(lo, 4))
    if not name or key in seen:
        continue
    seen.add(key)
    fee = (r.get("PARKINGCHRGE_INFO") or "").strip()   # 무료 / 유료 / 혼합
    p = {
        "n": name[:60],
        "se": (r.get("PRKPLCE_SE") or "").strip(),          # 공영 / 민영
        "ty": (r.get("PRKPLCE_TYPE") or "").strip(),        # 노상 / 노외 / 부설
        "ll": [round(la, 6), round(lo, 6)],
        "a": f"{gu} {m.group(2)}".strip()[:80],
        "c": num(r.get("PRKCMPRT")),
        "d": (r.get("OPER_DAY") or "").strip()[:30],
        "h": [span(r.get("WEEKDAY_OPER_OPEN_HHMM"), r.get("WEEKDAY_OPER_COLSE_HHMM")),
              span(r.get("SAT_OPER_OPER_OPEN_HHMM"), r.get("SAT_OPER_CLOSE_HHMM")),
              span(r.get("HOLIDAY_OPER_OPEN_HHMM"), r.get("HOLIDAY_CLOSE_OPEN_HHMM"))],
        "f": fee,
        "b": [num(r.get("BASIC_TIME")), num(r.get("BASIC_CHARGE"))],
        "u": [num(r.get("ADD_UNIT_TIME")), num(r.get("ADD_UNIT_CHARGE"))],
        "dy": num(r.get("DAY_CMMTKT")),
        "m": num(r.get("MONTH_CMMTKT")),
        "p": (r.get("METPAY") or "").strip()[:40],
        "x": re.sub(r"\s+", " ", (r.get("SPCMNT") or "")).strip()[:100],
        "t": (r.get("PHONE_NUMBER") or "").strip()[:20],
    }
    if not any(p["h"]):
        p.pop("h")
    if p["b"][0] is None and p["b"][1] is None:
        p.pop("b")
    if p["u"][0] is None and p["u"][1] is None:
        p.pop("u")
    p = {k: v for k, v in p.items() if v not in ("", None, 0) or k in ("b", "u")}
    out.setdefault(gu, []).append(p)

od = os.path.join(D, "parking")
os.makedirs(od, exist_ok=True)
for gu, L in out.items():
    L.sort(key=lambda p: (p["ll"][0], p["ll"][1]))
    with open(os.path.join(od, gu + ".json"), "w") as f:
        json.dump(L, f, ensure_ascii=False, separators=(",", ":"))
summary = {"v": time.strftime("%Y-%m-%d"), "n": sum(map(len, out.values())), "gu": {g: len(L) for g, L in sorted(out.items())}}
json.dump(summary, open(os.path.join(od, "summary.json"), "w"), ensure_ascii=False)
print("주차장", summary["n"], summary["gu"], file=sys.stderr)
