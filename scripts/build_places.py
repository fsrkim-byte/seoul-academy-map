"""도서관·스터디카페·돌봄·청소년시설을 사이트용 구별 파일로 만든다.

사용법: python3 build_places.py DATA_DIR
  입력: DATA_DIR/raw/libraries_all.json (전국도서관표준데이터, fetch_libraries.py)
        DATA_DIR/raw/kakao_도서관.json, DATA_DIR/raw/kakao_스터디카페.json (collect_places.py)
        DATA_DIR/cache_place.json (학원과 같은 카카오 장소는 스터디카페 목록에서 뺀다)
        DATA_DIR/gu/*.json (동 이름을 못 구한 도서관은 가장 가까운 학원의 동을 쓴다)
  결과: DATA_DIR/places/<구>.json, DATA_DIR/places/summary.json

도서관 운영 주체 구분
  국립: 이름에 국립·국회
  시립: 서울도서관, 서울시교육청 소속 도서관·평생학습관
  구립: 구청·구 문화재단·구 시설공단 등이 운영하거나, 카카오 분류가 국공립도서관인 곳, 'OO동 작은도서관'처럼 동 이름을 단 곳
  사립: 그 밖의 작은도서관(아파트·교회·법인·개인 등)
"""
import json, math, os, re, sys, glob, difflib

D = sys.argv[1]
J = lambda p: json.load(open(os.path.join(D, p))) if os.path.exists(os.path.join(D, p)) else {}

EDU = {"강남도서관", "강동도서관", "강서도서관", "개포도서관", "고덕학습관", "고덕평생학습관", "고척도서관", "구로도서관", "남산도서관",
       "노원평생학습관", "도봉도서관", "동대문도서관", "동작도서관", "마포평생학습관", "서대문도서관", "송파도서관", "양천도서관",
       "영등포평생학습관", "용산도서관", "정독도서관", "종로도서관", "서울시교육청어린이도서관", "서울특별시교육청어린이도서관", "마포평생학습관아현분관"}
EXCLUDE = re.compile(r"대학|학교|초등|중학|고등|연구|병원|법원|기업|회사|주식회사|사내|본사")
GU_OP = re.compile(r"구청|구립|문화재단|시설관리공단|도시관리공단|구시설|문화원|주민센터|구\s*도서관|구립도서관|자치회관")


def dist(a, b):
    return math.hypot((a[0] - b[0]) * 111000, (a[1] - b[1]) * 88000)


def norm(s):
    return re.sub(r"[^0-9a-z가-힣]", "", re.sub(r"\(.*?\)", "", s.lower())).replace("서울특별시", "").replace("서울시", "")


def lib_type(name, op="", kcat="", se=""):
    n = name.replace(" ", "")
    if re.search(r"국립|국회도서관", n) or "국립" in op:
        return "국립"
    if n in EDU or any(n.startswith(e) for e in EDU if len(e) > 5) or "교육청" in op or "교육청" in n or n.startswith("서울도서관") or "시립" in n \
            or op.replace(" ", "") in ("서울특별시", "서울특별시청", "서울시"):
        return "시립"
    if "구립" in n or GU_OP.search(op) or re.search(r"구청|^\S+구\s", name):
        return "구립"
    if se in ("공공도서관", "어린이도서관") or kcat.endswith("국공립도서관"):
        return "구립"
    if re.search(r"(동|가)\d*\s*작은도서관$|주민센터|자치회관|구\s*작은도서관", name):
        return "구립"
    return "사립"


def addr_parts(addr):
    m = re.match(r"서울\S*\s+(\S+구)\s+(\S+?(?:동|가)\d*)\s", addr + " ")
    return (m.group(1), m.group(2)) if m else (re.match(r"서울\S*\s+(\S+구)", addr).group(1) if re.match(r"서울\S*\s+(\S+구)", addr) else "", "")


# 학원 좌표·동 (동 이름 보충용)
acad = []
for f in glob.glob(os.path.join(D, "gu", "*.json")):
    for r in json.load(open(f)):
        if r[16] and r[4]:
            acad.append((r[16], r[3], r[4]))


def near_dong(ll, gu):
    best, bd = "", 600
    for a, g, d in acad:
        if g == gu and abs(a[0] - ll[0]) < 0.006 and abs(a[1] - ll[1]) < 0.007:
            x = dist(a, ll)
            if x < bd:
                best, bd = d, x
    return best


def hhmm(a, b):
    a, b = (a or "").strip(), (b or "").strip()
    return f"{a}~{b}" if a and b and a != "00:00" and a != b else ""


out = []
# 1) 카카오 도서관
kl = J("raw/kakao_도서관.json")
klibs = []
for v in kl.values():
    if "학습시설 > 도서관" not in v["category_name"] or not v["address_name"].startswith("서울") or EXCLUDE.search(v["place_name"]):
        continue
    klibs.append(v)

# 2) 표준데이터(서울) — 카카오와 같은 곳은 합친다
std = [x for x in (J("raw/libraries_all.json").get("rows") or []) if x["CTPRVN_NM"].startswith("서울") and x["LBRRY_SE"] != "학교도서관"]
used = set()
for x in std:
    try:
        ll = [round(float(x["LATITUDE"]), 6), round(float(x["LONGITUDE"]), 6)]
    except ValueError:
        continue
    nm = x["LBRRY_NM"].strip()
    match = None
    for v in klibs:
        if v["id"] in used:
            continue
        kll = (float(v["y"]), float(v["x"]))
        if dist(ll, kll) < 250 and (difflib.SequenceMatcher(None, norm(nm), norm(v["place_name"])).ratio() >= 0.6
                                    or (x["PHONE_NUMBER"] and re.sub(r"\D", "", x["PHONE_NUMBER"]) == re.sub(r"\D", "", v["phone"]))):
            match = v
            break
    if match:
        used.add(match["id"])
    gu = (x["SIGNGU_NM"].split() or [""])[-1] or addr_parts(x["RDNMADR"])[0]
    dong = addr_parts(match["address_name"])[1] if match else ""
    hours = " · ".join(t for t in (
        ("평일 " + hhmm(x["WEEKDAY_OPER_OPEN_HHMM"], x["WEEKDAY_OPER_COLSE_HHMM"])) if hhmm(x["WEEKDAY_OPER_OPEN_HHMM"], x["WEEKDAY_OPER_COLSE_HHMM"]) else "",
        ("토 " + hhmm(x["SAT_OPER_OPER_OPEN_HHMM"], x["SAT_OPER_CLOSE_HHMM"])) if hhmm(x["SAT_OPER_OPER_OPEN_HHMM"], x["SAT_OPER_CLOSE_HHMM"]) else "",
        ("공휴일 " + hhmm(x["HOLIDAY_OPER_OPEN_HHMM"], x["HOLIDAY_CLOSE_OPEN_HHMM"])) if hhmm(x["HOLIDAY_OPER_OPEN_HHMM"], x["HOLIDAY_CLOSE_OPEN_HHMM"]) else "") if t)
    info = {k: v for k, v in {"hours": hours, "close": x["CLOSE_DAY"].strip(), "seats": x["SEAT_CO"] if x["SEAT_CO"] not in ("", "0") else "",
                              "books": x["BOOK_CO"] if x["BOOK_CO"] not in ("", "0") else "", "op": x["OPER_INSTITUTION_NM"].strip(),
                              "web": x["HOMEPAGE_URL"].strip(), "cat": x["LBRRY_SE"]}.items() if v}
    out.append({"id": ("L" + match["id"]) if match else ("LS" + re.sub(r"\D", "", f"{ll[0]:.5f}{ll[1]:.5f}")[-12:]), "kind": "도서관",
                "sub": lib_type(nm, x["OPER_INSTITUTION_NM"], match["category_name"] if match else "", x["LBRRY_SE"]),
                "name": nm, "gu": gu, "dong": dong, "addr": x["RDNMADR"].replace("서울특별시 ", ""),
                "tel": x["PHONE_NUMBER"].strip() or (match["phone"] if match else ""), "ll": ll, "info": info, "src": "std"})

for v in klibs:
    if v["id"] in used:
        continue
    gu, dong = addr_parts(v["address_name"])
    out.append({"id": "L" + v["id"], "kind": "도서관", "sub": lib_type(v["place_name"], kcat=v["category_name"]), "name": v["place_name"],
                "gu": gu, "dong": dong, "addr": (v["road_address_name"] or v["address_name"]).replace("서울 ", "", 1), "tel": v["phone"],
                "ll": [round(float(v["y"]), 6), round(float(v["x"]), 6)], "info": {"cat": v["category_name"].split(" > ")[-1]}, "src": "kakao"})

# 3) 스터디카페 — 교육청에 독서실로 등록돼 학원 목록에 이미 있는 곳은 뺀다
acad_ids = {v.get("id") for v in J("cache_place.json").values() if v.get("id")}
for v in J("raw/kakao_스터디카페.json").values():
    cat = v["category_name"]
    if not v["address_name"].startswith("서울") or v["id"] in acad_ids:
        continue
    if "스터디카페" not in cat and not ("독서실" in cat and re.search(r"스터디", v["place_name"])):
        continue
    gu, dong = addr_parts(v["address_name"])
    out.append({"id": "C" + v["id"], "kind": "스터디카페", "sub": "", "name": v["place_name"], "gu": gu, "dong": dong,
                "addr": (v["road_address_name"] or v["address_name"]).replace("서울 ", "", 1), "tel": v["phone"],
                "ll": [round(float(v["y"]), 6), round(float(v["x"]), 6)], "info": {"cat": cat.split(" > ")[-1]}, "src": "kakao"})

# 4) 돌봄(지역아동센터·우리동네키움센터·다함께돌봄센터)과 청소년시설(수련관·문화의집·청소년센터) — 카카오 장소
def care_sub(nm):
    if re.search(r"주차장|본부|사무국|협의회|연합회", nm): return ""
    if re.search(r"키움센터", nm): return "키움센터"
    if re.search(r"다함께\s*돌봄", nm): return "다함께돌봄"
    if re.search(r"지역\s*아동\s*센[터타]", nm): return "지역아동센터"
    return ""
def youth_sub(nm, cat):
    if re.search(r"상담|복지센터|쉼터|자립|심리|마음|성문화|지원센터|꿈드림|주차장|수영장|극장|점핑|수련원", nm): return ""   # 상담·보호 시설, 부속 시설은 뺀다
    if re.search(r"수련관|수련원", nm): return "수련관"
    if re.search(r"문화의\s*집", nm): return "문화의집"
    if re.search(r"청소년.*(센터|문화센터|활동센터|공간)", nm) and re.search(r"청소년|수련|문화", cat): return "청소년센터"
    return ""
for kind, fn in (("돌봄", lambda v: care_sub(v["place_name"])), ("청소년시설", lambda v: youth_sub(v["place_name"], v["category_name"]))):
    for v in J(f"raw/kakao_{kind}.json").values():
        if not v["address_name"].startswith("서울"):
            continue
        sub = fn(v)
        if not sub:
            continue
        gu, dong = addr_parts(v["address_name"])
        out.append({"id": ("K" if kind == "돌봄" else "Y") + v["id"], "kind": kind, "sub": sub, "name": v["place_name"], "gu": gu, "dong": dong,
                    "addr": (v["road_address_name"] or v["address_name"]).replace("서울 ", "", 1), "tel": v["phone"],
                    "ll": [round(float(v["y"]), 6), round(float(v["x"]), 6)], "info": {"cat": v["category_name"].split(" > ")[-1]}, "src": "kakao"})

# 문 열기 전(예정)·운영 안 하는 곳은 빼고, 같은 도서관의 자료실별 중복은 하나로
out = [p for p in out if not re.search(r"예정\)|미운영|폐관|휴관중", p["name"])]
ded = []
for p in out:
    if not any(q["kind"] == p["kind"] and norm(q["name"]) == norm(p["name"]) and dist(q["ll"], p["ll"]) < 150 for q in ded):
        ded.append(p)
out = ded
# 홈페이지 보충
#  - 국립: 대표 사이트가 확실한 곳만
#  - 구립: 같은 구의 다른 구립도서관들이 공통으로 쓰는 통합 홈페이지(표준데이터에 실제로 나온 주소)
NATIONAL_WEB = {"국립중앙도서관": "https://www.nl.go.kr", "국회도서관": "https://www.nanet.go.kr",
                "국립어린이청소년도서관": "https://www.nlcy.go.kr", "국립장애인도서관": "https://www.nld.go.kr"}
from urllib.parse import urlparse
from collections import Counter
#  - 시립: 서울시교육청 도서관·평생학습관은 교육청 통합 홈페이지(소속 도서관 자료 검색·예약), 서울도서관은 자기 사이트
#  - 이름이 같은 도서관(카카오·표준데이터 중복)은 홈페이지를 나눠 쓴다
SEN_WEB, SEOUL_LIB_WEB = "https://lib.sen.go.kr", "https://lib.seoul.go.kr"


def lib_key(p):   # '서초구립우면도서관'·'우면도서관' → '우면도서관'
    n = re.sub(r"\(.*?\)|\s", "", p["name"])
    n = re.sub(r"^(서울특별시|서울시)", "", n)
    n = re.sub("^" + p["gu"], "", n)
    return re.sub(r"^(구립|시립)", "", n)


def base_domain(host):   # naegok.seocholib.or.kr → seocholib.or.kr
    h = host.split(".")
    return ".".join(h[-3:] if len(h) >= 3 and h[-2] in ("or", "go", "co", "ac", "re", "ne", "seoul") else h[-2:])


named = {}
for p in out:
    if p["kind"] == "도서관" and p["info"].get("web"):
        named.setdefault((p["gu"], lib_key(p)), p["info"]["web"])
portal = {}
for gu in {p["gu"] for p in out}:
    c, hosts = Counter(), Counter()
    for p in out:
        w = p["info"].get("web")
        if p["gu"] == gu and p["kind"] == "도서관" and p["sub"] == "구립" and w:
            u = urlparse(w if "://" in w else "http://" + w)
            if u.hostname:
                c[base_domain(u.hostname)] += 1
                hosts[(u.scheme, u.hostname)] += 1
    if c:
        dom, n = c.most_common(1)[0]
        if n >= 3 and n >= sum(c.values()) * 0.6:   # 그 구에서 대부분이 같은 사이트(하위 주소 포함)를 쓸 때만
            hs = [h for h in hosts if base_domain(h[1]) == dom]
            pick = next((h for h in hs if h[1] in (dom, "www." + dom)), None) or max(hs, key=lambda h: hosts[h])
            portal[gu] = f"{pick[0]}://{pick[1]}"
for p in out:
    if p["kind"] != "도서관" or p["info"].get("web"):
        continue
    nm = p["name"].replace(" ", "")
    if nm in NATIONAL_WEB:
        p["info"]["web"] = NATIONAL_WEB[nm]
    elif (p["gu"], lib_key(p)) in named:
        p["info"]["web"] = named[(p["gu"], lib_key(p))]
    elif p["sub"] == "시립" and nm.startswith("서울도서관"):
        p["info"]["web"] = SEOUL_LIB_WEB
    elif p["sub"] == "시립" and ("교육청" in nm or "평생학습관" in nm or nm in EDU or any(nm.startswith(e) for e in EDU if len(e) > 5)):
        p["info"]["web"] = SEN_WEB
        p["info"]["webNote"] = "서울시교육청 도서관 통합 홈페이지"
    elif p["sub"] == "구립" and p["gu"] in portal:
        p["info"]["web"] = portal[p["gu"]]
        p["info"]["webNote"] = "구립도서관 통합 홈페이지"

# id가 겹치면(같은 건물의 다른 도서관 등) 뒤에 번호를 붙여 하나뿐이게 한다
seen = set()
for p in out:
    base, n = p["id"], 2
    while p["id"] in seen:
        p["id"] = f"{base[:17]}-{n}"
        n += 1
    seen.add(p["id"])
for p in out:
    if not p["dong"] and p["gu"]:
        p["dong"] = near_dong(p["ll"], p["gu"])

by_gu = {}
for p in out:
    if p["gu"].endswith("구"):
        by_gu.setdefault(p["gu"], []).append(p)
os.makedirs(os.path.join(D, "places"), exist_ok=True)
for f in glob.glob(os.path.join(D, "places", "*.json")):
    os.remove(f)
summary = {"도서관": {}, "스터디카페": 0, "돌봄": 0, "청소년시설": 0}
for gu, ps in by_gu.items():
    ps.sort(key=lambda p: (p["kind"], p["name"]))
    with open(os.path.join(D, "places", gu + ".json"), "w") as f:
        f.write("[\n" + ",\n".join(json.dumps(p, ensure_ascii=False, separators=(",", ":")) for p in ps) + "\n]\n")
    for p in ps:
        if p["kind"] == "도서관":
            summary["도서관"][p["sub"]] = summary["도서관"].get(p["sub"], 0) + 1
        else:
            summary[p["kind"]] += 1
json.dump(summary, open(os.path.join(D, "places", "summary.json"), "w"), ensure_ascii=False)
print("도서관", sum(summary["도서관"].values()), summary["도서관"], "· 스터디카페", summary["스터디카페"], "· 돌봄", summary["돌봄"], "· 청소년시설", summary["청소년시설"], "· 구", len(by_gu))
