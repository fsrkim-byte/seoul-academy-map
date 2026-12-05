"""카카오 로컬 키워드 검색으로 서울 전체의 도서관·스터디카페 장소를 모은다.

사용법: KAKAO_REST_KEY=... python3 collect_places.py OUT_DIR [종류 ...]
  종류: 도서관, 스터디카페, 돌봄, 청소년시설 (생략하면 전부)
  결과: OUT_DIR/kakao_<종류>.json  ({장소id: 장소})
- 서울을 격자로 나눠 검색하고, 한 칸에 결과가 45개(카카오 최대)를 넘으면 4등분해서 다시 찾는다.
- 칸마다 결과를 캐시에 저장하므로 끊겨도 다시 실행하면 이어서 한다.
"""
import json, os, sys, time, urllib.parse, urllib.request

OUT = sys.argv[1]
KEY = os.environ.get("KAKAO_REST_KEY", "")
API = "https://dapi.kakao.com/v2/local/search/keyword.json?"
SEOUL = (126.76, 37.41, 127.19, 37.72)   # 경도1, 위도1, 경도2, 위도2
QUERIES = {"도서관": ["도서관"], "스터디카페": ["스터디카페"],
           "돌봄": ["지역아동센터", "우리동네키움센터", "다함께돌봄센터"],
           "청소년시설": ["청소년수련관", "청소년문화의집", "청소년센터"]}
ONLY = sys.argv[2:] or list(QUERIES)
calls = 0


def call(params):
    global calls
    req = urllib.request.Request(API + urllib.parse.urlencode(params), headers={"Authorization": "KakaoAK " + KEY})
    for i in range(6):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                calls += 1
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise SystemExit(f"카카오 인증 실패 HTTP {e.code}")
            time.sleep(3 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    return {}


def search(q, rect, found, depth=0):
    x1, y1, x2, y2 = rect
    docs, total = [], 0
    for page in (1, 2, 3):
        d = call({"query": q, "rect": f"{x1},{y1},{x2},{y2}", "page": page, "size": 15})
        meta = d.get("meta") or {}
        total = meta.get("total_count", 0)
        docs += d.get("documents") or []
        if meta.get("is_end", True):
            break
    for doc in docs:
        found[doc["id"]] = {k: doc.get(k, "") for k in ("id", "place_name", "category_name", "phone", "address_name", "road_address_name", "x", "y", "place_url")}
    if total > 45 and depth < 7:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        for r in ((x1, y1, mx, my), (mx, y1, x2, my), (x1, my, mx, y2), (mx, my, x2, y2)):
            search(q, r, found, depth + 1)


for name, qs in QUERIES.items():
    if name not in ONLY:
        continue
    path = os.path.join(OUT, f"kakao_{name}.json")
    found = json.load(open(path)) if os.path.exists(path) else {}
    x1, y1, x2, y2 = SEOUL
    n = 6
    for i in range(n):
        for j in range(n):
            rect = (x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * j / n, x1 + (x2 - x1) * (i + 1) / n, y1 + (y2 - y1) * (j + 1) / n)
            for q in qs:
                search(q, tuple(round(v, 6) for v in rect), found)
        json.dump(found, open(path, "w"), ensure_ascii=False)
        print(name, f"{i + 1}/{n}", len(found), "호출", calls, flush=True)
    print(name, "완료", len(found), flush=True)
