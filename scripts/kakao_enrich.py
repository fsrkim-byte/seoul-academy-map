"""카카오 로컬 API로 대상 지역 학원의 좌표를 구하고, 카카오맵 장소 등록 여부를 대조한다.

사용법:
  python3 kakao_enrich.py ALL_JSON OUT_DIR [반경m=700]
    ALL_JSON : build_data.py 가 만든 서울 전체 academies.json
    OUT_DIR  : 결과 저장 폴더 (cache_geo.json, cache_place.json, academies.json, meta.json)

인증: 요청 헤더 Authorization: KakaoAK <REST키>
  - 환경의 Network secret(dapi.kakao.com)으로 넣었다면 그대로 실행
  - 아니면 KAKAO_REST_KEY 환경변수
"""
import json, math, os, re, sys, time, urllib.parse, urllib.request, difflib, datetime
from concurrent.futures import ThreadPoolExecutor

all_json, out_dir = sys.argv[1], sys.argv[2]
RADIUS = int(sys.argv[3]) if len(sys.argv) > 3 else 700
KEY = os.environ.get("KAKAO_REST_KEY", "placeholder")
API = "https://dapi.kakao.com/v2/local/search/"
os.makedirs(out_dir, exist_ok=True)

def call(kind, **params):
    url = API + kind + ".json?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": "KakaoAK " + KEY})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise SystemExit(f"카카오 인증 실패 HTTP {e.code}: {e.read()[:300]!r}")
            time.sleep(1.5 * (attempt + 1))
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return {}

def load(name):
    p = os.path.join(out_dir, name)
    return json.load(open(p)) if os.path.exists(p) else {}

def save(name, obj):
    json.dump(obj, open(os.path.join(out_dir, name), "w"), ensure_ascii=False, separators=(",", ":"))

def dist(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))

def road_key(addr):
    m = re.match(r"(\S+구)\s+(\S+)\s+([0-9]+(?:-[0-9]+)?)", addr)
    return " ".join(m.groups()) if m else None

# 1) 기준점: 카카오 키워드 검색으로 역·교차로 좌표
CENTERS = [("은행사거리", "중계동 은행사거리"), ("노원역", "노원역 4호선"), ("창동역", "창동역 1호선")]
centers = load("centers.json")
for key, q in CENTERS:
    if key not in centers:
        d = call("keyword", query=q, size=1)
        doc = (d.get("documents") or [None])[0]
        if not doc:
            raise SystemExit(f"기준점 검색 실패: {q}")
        centers[key] = [float(doc["y"]), float(doc["x"]), doc["place_name"]]
save("centers.json", centers)
print("centers", centers)

# 2) 노원구·도봉구 학원 주소 → 좌표
rows = json.load(open(all_json))
cand = [r for r in rows if r[3] in ("노원구", "도봉구")]
geo = load("cache_geo.json")
todo = sorted({k for k in (road_key(r[5]) for r in cand) if k} - set(geo))
print("geocode todo", len(todo), "cached", len(geo))

def geocode(k):
    d = call("address", query="서울특별시 " + k, size=1)
    doc = (d.get("documents") or [None])[0]
    return k, ([round(float(doc["y"]), 6), round(float(doc["x"]), 6)] if doc else None)

with ThreadPoolExecutor(6) as ex:
    for i, (k, v) in enumerate(ex.map(geocode, todo), 1):
        geo[k] = v
        if i % 300 == 0:
            save("cache_geo.json", geo); print(" geocoded", i)
save("cache_geo.json", geo)

# 3) 반경 안 학원 고르기
target = []
for r in cand:
    ll = geo.get(road_key(r[5]) or "")
    if not ll:
        continue
    near = []
    for key, c in centers.items():
        d = dist(ll, c[:2])
        if d <= RADIUS:
            near.append([key, round(d)])
    if near:
        near.sort(key=lambda x: x[1])
        target.append((r, ll, near))
print("in radius", len(target))

# 4) 카카오맵 장소 대조 (학원 카테고리 AC5, 건물 반경 150m 안)
def norm(s):
    s = re.sub(r"\(.*?\)|주식회사|\(주\)|㈜", "", s)
    s = re.sub(r"(학원|교습소|어학원|공부방|아카데미|academy)", "", s, flags=re.I)
    return re.sub(r"[^0-9a-zA-Z가-힣]", "", s).lower()

place = load("cache_place.json")

def match(item):
    r, ll, _ = item
    if place.get(r[0]):
        return r[0], place[r[0]]
    best = None
    queries = [r[1], re.sub(r"(학원|교습소)$", "", r[1])]
    for q in dict.fromkeys(queries):
        d = call("keyword", query=q, x=ll[1], y=ll[0], radius=300, sort="distance", size=15)
        for doc in d.get("documents") or []:
            sim = difflib.SequenceMatcher(None, norm(r[1]), norm(doc["place_name"])).ratio()
            dd = dist(ll, (float(doc["y"]), float(doc["x"])))
            same_tel = bool(r[6]) and re.sub(r"\D", "", r[6]) == re.sub(r"\D", "", doc.get("phone") or "")
            score = sim + (0.5 if same_tel else 0) - dd / 1000
            if (sim >= 0.6 or same_tel) and dd <= 250 and (not best or score > best["score"]):
                best = {"score": round(score, 3), "id": doc["id"], "name": doc["place_name"], "url": doc["place_url"],
                        "phone": doc.get("phone") or "", "cat": doc.get("category_name") or "", "ll": [float(doc["y"]), float(doc["x"])],
                        "addr": doc.get("address_name") or "", "road": doc.get("road_address_name") or "",
                        "sim": round(sim, 2), "tel_match": same_tel}
        if best and best["sim"] >= 0.85:
            break
    if not best:
        best = building_match(r, ll)
    return r[0], best or {}

_bcache = {}
def building_docs(ll):
    """같은 건물(반경 80m)의 학원 카테고리(AC5) 장소 전부."""
    key = f"{ll[0]:.5f},{ll[1]:.5f}"
    if key not in _bcache:
        docs = []
        for page in (1, 2, 3):
            d = call("category", category_group_code="AC5", x=ll[1], y=ll[0], radius=80, sort="distance", page=page, size=15)
            docs += d.get("documents") or []
            if (d.get("meta") or {}).get("is_end", True):
                break
        _bcache[key] = docs
    return _bcache[key]

GENERIC = r"(수학|영어|국어|과학|사회|미술|음악|피아노|바이올린|논술|독서|토론|전문|영재|입시|보습|종합|초등|중등|고등|센터|본관|신관|분원|지점|캠퍼스|[0-9]+관|제?[0-9]+|중계|노원|상계|창동|은행사거리|본점|점$|관$)"

def core(s):
    return re.sub(GENERIC, "", norm(s))

def building_match(r, ll):
    tel = re.sub(r"\D", "", r[6] or "")
    if tel in ("020000000", "0200000000"):
        tel = ""
    nn = norm(r[1])
    best = None
    for doc in building_docs(ll):
        dn = norm(doc["place_name"])
        same_tel = bool(tel) and tel == re.sub(r"\D", "", doc.get("phone") or "")
        ca, cb = core(r[1]), core(doc["place_name"])
        short, long_ = sorted((ca, cb), key=len)
        contain = len(short) >= 2 and short in long_ and (len(short) >= 3 or long_.startswith(short))
        sim = difflib.SequenceMatcher(None, nn, dn).ratio()
        csim = difflib.SequenceMatcher(None, ca, cb).ratio() if len(ca) >= 2 and len(cb) >= 2 else 0
        if same_tel or contain or csim >= 0.8:
            score = sim + (1 if same_tel else 0) + (0.5 if contain else 0)
            if not best or score > best["score"]:
                best = {"score": round(score, 3), "id": doc["id"], "name": doc["place_name"], "url": doc["place_url"],
                        "phone": doc.get("phone") or "", "cat": doc.get("category_name") or "", "ll": [float(doc["y"]), float(doc["x"])],
                        "addr": doc.get("address_name") or "", "road": doc.get("road_address_name") or "",
                        "sim": round(sim, 2), "tel_match": same_tel, "how": "building"}
    return best

with ThreadPoolExecutor(6) as ex:
    for i, (aid, res) in enumerate(ex.map(match, target), 1):
        place[aid] = res
        if i % 200 == 0:
            save("cache_place.json", place); print(" matched", i)
save("cache_place.json", place)

# 5) 사이트용 데이터
out = []
stat = {"total": 0, "kakao": 0}
for r, ll, near in target:
    p = place.get(r[0]) or {}
    kk = None
    if p.get("id"):
        kk = {"id": p["id"], "url": p["url"].replace("http://", "https://"), "name": p["name"], "phone": p["phone"], "cat": p["cat"],
              "road": p.get("road", ""), "addr": p.get("addr", "")}
    rec = r[:16] + [ll, near, kk]
    if re.fullmatch(r"0\d{1,2}-?0{3,4}-?0{4}", rec[6] or ""):
        rec[6] = ""
    if not rec[6] and p.get("phone"):
        rec[6] = p["phone"]
    out.append(rec)
    stat["total"] += 1
    stat["kakao"] += bool(p.get("id"))
    for k, _ in near:
        stat["area:" + k] = stat.get("area:" + k, 0) + 1
out.sort(key=lambda x: (x[17][0][1], x[1]))
with open(os.path.join(out_dir, "academies.json"), "w") as f:
    f.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out) + "\n]\n")
meta = json.load(open(os.path.join(os.path.dirname(all_json), "meta.json")))
meta["columns"] = meta["columns"][:16] + ["ll", "near", "kakao"]
meta["areas"] = [k for k, _ in CENTERS]
meta["centers"] = centers
meta["radius"] = RADIUS
meta["verifiedAt"] = datetime.date.today().isoformat()
meta["counts"] = stat
json.dump(meta, open(os.path.join(out_dir, "meta.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(stat, ensure_ascii=False))
