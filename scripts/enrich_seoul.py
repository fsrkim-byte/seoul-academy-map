"""서울 전체 학원을 카카오 로컬 API로 좌표 변환하고 카카오맵 장소와 대조한다 (캐시만 채움).

사용법:
  KAKAO_REST_KEY=... python3 enrich_seoul.py ALL_JSON CACHE_DIR
    ALL_JSON  : build_data.py 가 만든 서울 전체 academies.json
    CACHE_DIR : cache_geo.json, cache_place.json, cache_building.json 을 두는 폴더

- 몇백 건마다 캐시를 저장하므로 중간에 끊겨도 다시 실행하면 이어서 한다.
- 하루 호출 한도에 걸리면(HTTP 429 반복) 캐시를 저장하고 종료 코드 2로 끝난다.
- 사이트용 파일은 build_site_data.py 가 캐시로부터 만든다.
"""
import json, os, re, sys, time, threading, urllib.parse, urllib.request, difflib
from concurrent.futures import ThreadPoolExecutor

all_json, cache_dir = sys.argv[1], sys.argv[2]
KEY = os.environ.get("KAKAO_REST_KEY", "placeholder")
API = "https://dapi.kakao.com/v2/local/search/"
FIRST = ["노원구", "도봉구", "강북구", "성북구", "중랑구"]   # 먼저 처리할 구
lock = threading.Lock()
stats = {"calls": 0}


class Quota(Exception):
    pass


def call(kind, **params):
    url = API + kind + ".json?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": "KakaoAK " + KEY})
    throttled = 0
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                with lock:
                    stats["calls"] += 1
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read()[:300]
            if e.code in (401, 403):
                raise SystemExit(f"카카오 인증 실패 HTTP {e.code}: {body!r}")
            if e.code == 429:
                throttled += 1
                if throttled >= 4:
                    raise Quota(body)
                time.sleep(5 * throttled)
                continue
            time.sleep(1.5 * (attempt + 1))
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return {}


def load(name):
    p = os.path.join(cache_dir, name)
    return json.load(open(p)) if os.path.exists(p) else {}


def save(name, obj):
    p = os.path.join(cache_dir, name)
    for _ in range(20):   # 다른 스레드가 쓰는 중이면 다시 시도
        try:
            data = json.dumps(dict(obj), ensure_ascii=False, separators=(",", ":"))
            break
        except RuntimeError:
            time.sleep(0.05)
    with open(p + ".tmp", "w") as f:
        f.write(data)
    os.replace(p + ".tmp", p)


def dist(a, b):
    import math
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def road_key(addr):
    m = re.match(r"(\S+구)\s+(\S+)\s+([0-9]+(?:-[0-9]+)?)", addr)
    return " ".join(m.groups()) if m else None


def norm(s):
    s = re.sub(r"\(.*?\)|주식회사|\(주\)|㈜", "", s)
    s = re.sub(r"(학원|교습소|어학원|공부방|아카데미|academy)", "", s, flags=re.I)
    return re.sub(r"[^0-9a-zA-Z가-힣]", "", s).lower()


GENERIC = r"(수학|영어|국어|과학|사회|미술|음악|피아노|바이올린|논술|독서|토론|전문|영재|입시|보습|종합|초등|중등|고등|센터|본관|신관|분원|지점|캠퍼스|[0-9]+관|제?[0-9]+|중계|노원|상계|창동|은행사거리|본점|점$|관$)"


def core(s):
    return re.sub(GENERIC, "", norm(s))


def slim(doc):
    return {"id": doc["id"], "name": doc["place_name"], "url": doc["place_url"], "phone": doc.get("phone") or "",
            "cat": doc.get("category_name") or "", "y": float(doc["y"]), "x": float(doc["x"]),
            "addr": doc.get("address_name") or "", "road": doc.get("road_address_name") or ""}


def hit(d, sim, same_tel, how, score):
    return {"score": round(score, 3), "id": d["id"], "name": d["name"], "url": d["url"], "phone": d["phone"], "cat": d["cat"],
            "ll": [d["y"], d["x"]], "addr": d["addr"], "road": d["road"], "sim": round(sim, 2), "tel_match": same_tel, "how": how}


def clean_tel(t):
    t = re.sub(r"\D", "", t or "")
    return "" if re.fullmatch(r"0\d{1,2}0{7,8}", t) else t


rows = json.load(open(all_json))
order = {g: i for i, g in enumerate(FIRST)}
rows.sort(key=lambda r: (order.get(r[3], 99), r[3]))
geo, place, bld = load("cache_geo.json"), load("cache_place.json"), load("cache_building.json")


def finish(code, msg):
    save("cache_geo.json", geo); save("cache_place.json", place); save("cache_building.json", bld)
    done = sum(1 for r in rows if r[0] in place)
    print(f"{msg} | 대조 완료 {done}/{len(rows)} · 확인 {sum(1 for v in place.values() if v.get('id'))} · 이번 호출 {stats['calls']}", flush=True)
    sys.exit(code)


def run(fn, items, every, label):
    with ThreadPoolExecutor(6) as ex:
        for i, _ in enumerate(ex.map(fn, items), 1):
            if i % every == 0:
                save("cache_geo.json", geo); save("cache_place.json", place); save("cache_building.json", bld)
                print(f" {label} {i}/{len(items)} (호출 {stats['calls']})", flush=True)


try:
    # 1) 주소 → 좌표
    todo = list(dict.fromkeys(k for k in (road_key(r[5]) for r in rows) if k and k not in geo))
    print("geocode todo", len(todo), "cached", len(geo), flush=True)

    def geocode(k):
        d = call("address", query="서울특별시 " + k, size=1)
        doc = (d.get("documents") or [None])[0]
        geo[k] = [round(float(doc["y"]), 6), round(float(doc["x"]), 6)] if doc else None

    run(geocode, todo, 500, "geocoded")
    save("cache_geo.json", geo)

    # 2) 건물 단위 대조: 같은 좌표(반경 80m)의 학원 카테고리 장소
    def building_docs(ll):
        key = f"{ll[0]:.5f},{ll[1]:.5f}"
        if key not in bld:
            docs = []
            for page in (1, 2, 3):
                d = call("category", category_group_code="AC5", x=ll[1], y=ll[0], radius=80, sort="distance", page=page, size=15)
                docs += [slim(x) for x in d.get("documents") or []]
                if (d.get("meta") or {}).get("is_end", True):
                    break
            bld[key] = docs
        return bld[key]

    def building_match(r, ll):
        tel = clean_tel(r[6])
        nn, ca = norm(r[1]), core(r[1])
        best = None
        for d in building_docs(ll):
            same_tel = bool(tel) and tel == re.sub(r"\D", "", d["phone"])
            cb = core(d["name"])
            short, long_ = sorted((ca, cb), key=len)
            contain = len(short) >= 2 and short in long_ and (len(short) >= 3 or long_.startswith(short))
            sim = difflib.SequenceMatcher(None, nn, norm(d["name"])).ratio()
            csim = difflib.SequenceMatcher(None, ca, cb).ratio() if len(ca) >= 2 and len(cb) >= 2 else 0
            if same_tel or contain or csim >= 0.8 or sim >= 0.85:
                score = sim + (1 if same_tel else 0) + (0.5 if contain else 0)
                if not best or score > best["score"]:
                    best = hit(d, sim, same_tel, "building", score)
        return best

    targets = [(r, geo.get(road_key(r[5]) or "")) for r in rows if r[0] not in place]
    targets = [(r, ll) for r, ll in targets if ll]
    print("building match todo", len(targets), flush=True)
    miss = []

    def step_building(item):
        r, ll = item
        b = building_match(r, ll)
        if b:
            place[r[0]] = b
        else:
            miss.append(item)

    run(step_building, targets, 1000, "building")

    # 3) 건물에서 못 찾은 곳만 키워드 검색 (반경 300m, 250m 이내)
    print("keyword todo", len(miss), flush=True)

    def step_keyword(item):
        r, ll = item
        best = None
        tel = clean_tel(r[6])
        for q in dict.fromkeys([r[1], re.sub(r"(학원|교습소)$", "", r[1])]):
            d = call("keyword", query=q, x=ll[1], y=ll[0], radius=300, sort="distance", size=15)
            for doc in d.get("documents") or []:
                s = slim(doc)
                sim = difflib.SequenceMatcher(None, norm(r[1]), norm(s["name"])).ratio()
                dd = dist(ll, (s["y"], s["x"]))
                same_tel = bool(tel) and tel == re.sub(r"\D", "", s["phone"])
                score = sim + (0.5 if same_tel else 0) - dd / 1000
                if (sim >= 0.6 or same_tel) and dd <= 250 and (not best or score > best["score"]):
                    best = hit(s, sim, same_tel, "keyword", score)
            if best and best["sim"] >= 0.85:
                break
        place[r[0]] = best or {}

    run(step_keyword, miss, 1000, "keyword")
except Quota as e:
    finish(2, f"카카오 하루 한도에 걸려 멈춤 ({e!r}). 내일 다시 실행하면 이어서 합니다")
except KeyboardInterrupt:
    finish(1, "중단됨")
finish(0, "완료")
