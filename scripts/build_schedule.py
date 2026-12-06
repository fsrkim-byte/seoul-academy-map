"""서울 초·중·고 학사일정(방학·개학·시험·휴업일 등)을 구별 파일로 만든다.
NEIS 「학사일정」(SchoolSchedule)을 학교마다 부른다. build_schools.py 를 먼저 돌려야 한다.
사용법: NEIS_KEY=... python3 scripts/build_schedule.py data [시작일 YYYYMMDD] [끝일 YYYYMMDD]
         (기본: 오늘부터 9개월). 한 달에 한 번쯤 다시 돌리면 된다.
결과: data/schedule/<구>.json  {학교코드: [[시작일, 끝일, 행사명], ...]}
받아오지 못한 학교는 기존 파일의 일정을 그대로 남긴다. 실패가 너무 많으면(20% 초과) 아무 파일도 바꾸지 않고 끝낸다.
GitHub Actions(.github/workflows/schedule.yml)가 매달 1일 자동으로 돌린다.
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
                    return code, rows, False
                time.sleep(1.5 * (i + 1))
        err = (j.get("RESULT") or {}).get("CODE", "")
        if err and err != "INFO-200":   # INFO-200 = 해당 데이터 없음. 그 밖의 코드(키 오류·호출 한도 등)는 실패로 본다
            return code, rows, False
        part = (j.get("SchoolSchedule") or [{}, {}])[1].get("row", [])
        rows += part
        if len(part) < 1000:
            return code, rows, True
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
    sdir = os.path.join(out_dir, "schedule")
    old = {}
    for gu in set(gu_of.values()):
        f = os.path.join(sdir, gu + ".json")
        if os.path.exists(f):
            old.update(json.load(open(f, encoding="utf-8")))
    res, failed, kept = collections.defaultdict(dict), 0, 0
    with cf.ThreadPoolExecutor(6) as ex:
        for i, (code, rows, ok) in enumerate(ex.map(fetch, gu_of)):
            if not ok:
                failed += 1
                if old.get(code):
                    res[gu_of[code]][code] = old[code]; kept += 1
                continue
            ev = ranges(rows)
            if ev:
                res[gu_of[code]][code] = ev
            if i % 200 == 0:
                print(i, "/", len(gu_of), flush=True)
    if failed > len(gu_of) * 0.2:
        sys.exit(f"받아오지 못한 학교가 {failed}/{len(gu_of)}곳이라 파일을 바꾸지 않습니다. NEIS 키나 서버 상태를 확인하세요.")
    os.makedirs(sdir, exist_ok=True)
    for gu, m in res.items():
        json.dump(m, open(os.path.join(out_dir, "schedule", gu + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("학교", sum(len(m) for m in res.values()), "곳 일정,", FROM, "~", TO, f"(실패 {failed}곳, 그중 기존 일정 유지 {kept}곳)")


main()
