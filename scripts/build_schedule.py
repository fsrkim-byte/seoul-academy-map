"""서울 초·중·고 학사일정(방학·개학·시험·휴업일 등)을 구별 파일로 만든다.
NEIS 「학사일정」(SchoolSchedule)을 학교마다 부른다. build_schools.py 를 먼저 돌려야 한다.
사용법: NEIS_KEY=... python3 scripts/build_schedule.py data [시작일 YYYYMMDD] [끝일 YYYYMMDD]
         (기본: 오늘부터 9개월). 한 달에 한 번쯤 다시 돌리면 된다.
결과: data/schedule/<구>.json  {학교코드: [[시작일, 끝일, 행사명], ...]}
"""
import collections, concurrent.futures as cf, datetime as dt, json, os, re, sys, time, urllib.parse, urllib.request

NEIS = os.environ["NEIS_KEY"]
out_dir = sys.argv[1]
today = dt.date.today()
FROM = sys.argv[2] if len(sys.argv) > 2 else today.strftime("%Y%m%d")
TO = sys.argv[3] if len(sys.argv) > 3 else (today + dt.timedelta(days=270)).strftime("%Y%m%d")
KEEP = re.compile(r"방학|개학|고사|시험|평가|휴업|졸업|입학|종업|수료|개교기념|수학여행|체험학습|축제|단축")
SKIP = re.compile(r"토요휴업|공휴일|대체공휴일|^\s*$")


def fetch(code):
    rows, p = [], 1
    while True:
        q = urllib.parse.urlencode({"KEY": NEIS, "Type": "json", "pIndex": p, "pSize": 1000, "ATPT_OFCDC_SC_CODE": "B10",
                                    "SD_SCHUL_CODE": code, "AA_FROM_YMD": FROM, "AA_TO_YMD": TO})
        for i in range(4):
            try:
                with urllib.request.urlopen("https://open.neis.go.kr/hub/SchoolSchedule?" + q, timeout=20) as r:
                    j = json.load(r)
                break
            except Exception:
                if i == 3:
                    return code, rows
                time.sleep(1.5 * (i + 1))
        part = (j.get("SchoolSchedule") or [{}, {}])[1].get("row", [])
        rows += part
        if len(part) < 1000:
            return code, rows
        p += 1


def ranges(rows):
    """같은 행사명이 이어진 날짜(주말 끼어도 4일 이내 간격)는 한 구간으로 묶는다."""
    by = collections.defaultdict(list)
    for r in rows:
        nm = re.sub(r"\s+", " ", (r.get("EVENT_NM") or "").strip())
        if not nm or SKIP.search(nm) or not KEEP.search(nm):
            continue
        by[nm].append(dt.datetime.strptime(r["AA_YMD"], "%Y%m%d").date())
    out = []
    for nm, ds in by.items():
        ds = sorted(set(ds))
        s = e = ds[0]
        for d in ds[1:]:
            if (d - e).days <= 4:
                e = d
            else:
                out.append([s.strftime("%Y%m%d"), e.strftime("%Y%m%d"), nm]); s = e = d
        out.append([s.strftime("%Y%m%d"), e.strftime("%Y%m%d"), nm])
    return sorted(out)


def main():
    schools = json.load(open(os.path.join(out_dir, "schools_geo.json"), encoding="utf-8"))
    gu_of = {s[0]: s[3] for s in schools}
    res = collections.defaultdict(dict)
    with cf.ThreadPoolExecutor(6) as ex:
        for i, (code, rows) in enumerate(ex.map(fetch, gu_of)):
            ev = ranges(rows)
            if ev:
                res[gu_of[code]][code] = ev
            if i % 200 == 0:
                print(i, "/", len(gu_of), flush=True)
    os.makedirs(os.path.join(out_dir, "schedule"), exist_ok=True)
    for gu, m in res.items():
        json.dump(m, open(os.path.join(out_dir, "schedule", gu + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("학교", sum(len(m) for m in res.values()), "곳 일정,", FROM, "~", TO)


main()
