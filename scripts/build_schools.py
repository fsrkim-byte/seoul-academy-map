"""서울 초·중·고 위치(우리 아이 학교 → 학원 동선용)를 만든다.
NEIS 「학교기본정보」로 주소를 받고, 카카오 주소 검색으로 좌표를 붙인다.
사용법: NEIS_KEY=... KAKAO_REST_KEY=... python3 scripts/build_schools.py data
결과: data/schools_geo.json  [[학교코드, 이름, 종류(초/중/고/특), 구, 위도, 경도], ...]
좌표 캐시는 data/cache_school_geo.json 에 남겨 다시 돌릴 때 재사용한다.
"""
import concurrent.futures as cf, json, os, re, sys, threading, time, urllib.parse, urllib.request

NEIS = os.environ["NEIS_KEY"]
KAKAO = os.environ["KAKAO_REST_KEY"]
out_dir = sys.argv[1]
KINDS = {"초등학교": "초", "중학교": "중", "고등학교": "고", "특수학교": "특"}


def get(url, headers=None):
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers=headers or {})
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.load(r)
        except Exception as e:  # 일시 오류는 다시 시도
            if i == 3:
                raise
            time.sleep(1.5 * (i + 1))


def neis_schools():
    rows = []
    for kind in KINDS:
        p = 1
        while True:
            q = urllib.parse.urlencode({"KEY": NEIS, "Type": "json", "pIndex": p, "pSize": 1000,
                                        "ATPT_OFCDC_SC_CODE": "B10", "SCHUL_KND_SC_NM": kind})
            j = get("https://open.neis.go.kr/hub/schoolInfo?" + q)
            part = (j.get("schoolInfo") or [{}, {}])[1].get("row", [])
            rows += part
            if len(part) < 1000:
                break
            p += 1
    return rows


def geocode(addr, name, cache):
    if addr in cache:
        return cache[addr]
    ll = None
    j = get("https://dapi.kakao.com/v2/local/search/address.json?" + urllib.parse.urlencode({"query": addr}),
            {"Authorization": "KakaoAK " + KAKAO})
    if j.get("documents"):
        d = j["documents"][0]
        ll = [round(float(d["y"]), 6), round(float(d["x"]), 6)]
    else:  # 주소로 못 찾으면 학교 이름으로
        j = get("https://dapi.kakao.com/v2/local/search/keyword.json?" + urllib.parse.urlencode({"query": "서울 " + name}),
                {"Authorization": "KakaoAK " + KAKAO})
        if j.get("documents"):
            d = j["documents"][0]
            ll = [round(float(d["y"]), 6), round(float(d["x"]), 6)]
    cache[addr] = ll
    return ll


def main():
    cpath = os.path.join(out_dir, "cache_school_geo.json")
    cache = json.load(open(cpath, encoding="utf-8")) if os.path.exists(cpath) else {}
    out, miss, todo = [], 0, []
    rows = neis_schools()
    print("NEIS 학교", len(rows), flush=True)
    for r in rows:
        code = (r.get("SD_SCHUL_CODE") or "").strip()
        name = (r.get("SCHUL_NM") or "").strip()
        addr = re.sub(r"\s+", " ", (r.get("ORG_RDNMA") or "").strip())
        if not code or not addr or name.startswith("(가칭)"):
            continue
        todo.append((code, name, KINDS[r["SCHUL_KND_SC_NM"]], addr))
    lock = threading.Lock()
    def one(t):
        try:
            return t, geocode(t[3], t[1], cache)
        except Exception as e:
            print("실패", t[1], e, flush=True)
            return t, None
    with cf.ThreadPoolExecutor(8) as ex:
        for i, (t, ll) in enumerate(ex.map(one, todo)):
            if i % 200 == 0:
                print(i, "/", len(todo), flush=True)
                with lock:
                    json.dump(dict(cache), open(cpath, "w", encoding="utf-8"), ensure_ascii=False)
            if not ll:
                miss += 1
                continue
            m = re.search(r"서울특별시\s+(\S+구)", t[3])
            out.append([t[0], t[1], t[2], m.group(1) if m else "", ll[0], ll[1]])
    out.sort(key=lambda x: (x[3], x[2], x[1]))
    json.dump(cache, open(cpath, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(out, open(os.path.join(out_dir, "schools_geo.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"학교 {len(out)}곳, 좌표 못 찾음 {miss}곳")


main()
