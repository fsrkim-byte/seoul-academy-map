#!/usr/bin/env python3
"""어린이보호구역 실제 범위: 경찰청_전국 보호구역 현황(data.go.kr 15142010) → data/zones.json

  DATAGO_KEY=<공공데이터포털 일반 인증키(Decoding)> python3 scripts/build_zones.py [data]

- 서울 25개 구(sggCd)를 받아 어린이보호구역(fcltTypeCd=1)만 남긴다.
- geometry(fturGeomVl)는 WKT 또는 GeoJSON, 좌표계는 위경도 또는 한국 TM 등을 자동 판별한다(TM이면 pyproj 필요).
- data/zones_probe.json 에 형식 요약(구별 건수, 형상 종류, 좌표계, 표본 앞부분)을 남긴다. 키·URL은 남기지 않는다.
- 키가 없거나 받기에 실패한 구는 기존 data/zones.json 의 그 구 데이터를 그대로 둔다.
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import date

URL = "https://apis.data.go.kr/1320000/safetyzonedtlinfo/getdtllist"
GU = {"11110": "종로구", "11140": "중구", "11170": "용산구", "11200": "성동구", "11215": "광진구", "11230": "동대문구", "11260": "중랑구",
      "11290": "성북구", "11305": "강북구", "11320": "도봉구", "11350": "노원구", "11380": "은평구", "11410": "서대문구", "11440": "마포구",
      "11470": "양천구", "11500": "강서구", "11530": "구로구", "11545": "금천구", "11560": "영등포구", "11590": "동작구", "11620": "관악구",
      "11650": "서초구", "11680": "강남구", "11710": "송파구", "11740": "강동구"}
SEOUL = (37.40, 37.72, 126.76, 127.19)   # 위도 최소·최대, 경도 최소·최대
CRS_TRY = [5186, 5179, 5181, 5174, 2097, 3857, 5185, 5187]   # 경찰청 자료는 5181(GRS80 중부). 5174(Bessel)가 먼저면 약 300m 어긋난다


# ---------- 받기 ----------
class Fatal(RuntimeError):
    """키·권한·접속 차단처럼 다시 해도 소용없는 오류"""


def scrub(text, key=""):
    t = re.sub(r"serviceKey=[^&\s\"'<]+", "serviceKey=***", str(text))
    for k in {key, urllib.parse.quote(key, safe=""), urllib.parse.quote_plus(key)} - {""}:
        t = t.replace(k, "***")
    return t


def err_brief(body):
    """게이트웨이 오류 본문(XML·JSON·HTML)에서 코드와 메시지만"""
    b = body.strip()
    codes = re.findall(r"<(?:returnReasonCode|resultCode|errCode|returnAuthMsg|resultMsg|errMsg)>([^<]{1,120})<", b)
    codes += re.findall(r'"(?:resultCode|resultMsg|errCode|errMsg|code|message)"\s*:\s*"([^"]{1,120})"', b)
    codes += re.findall(r"\b[A-Z][A-Z_]{8,}(?:_ERROR|_DENIED|_NULL|_EXCEEDS_ERROR|_IP)?\b", b)[:3]
    if codes:
        return " / ".join(dict.fromkeys(c.strip() for c in codes))[:200]
    t = re.sub(r"<[^>]+>", " ", b)
    return re.sub(r"\s+", " ", t).strip()[:200] or "(본문 없음)"


def get(q, key="", timeout=40):
    """(상태코드, 본문). HTTP 오류도 본문을 읽어 돌려준다"""
    try:
        with urllib.request.urlopen(URL + "?" + urllib.parse.urlencode(q), timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")
        except Exception:
            body = ""
        return e.code, body


def fetch(key, sgg, page):
    q = {"serviceKey": key, "sggCd": sgg, "numOfRows": 1000, "pageNo": page, "type": "json", "_type": "json"}
    last = None
    for i in range(3):
        try:
            st, raw = get(q, key)
        except Exception as e:   # 연결 실패·시간 초과
            last = type(e).__name__ + ": " + scrub(e, key)[:200]
            time.sleep(1.5 * (i + 1)); continue
        if st in (401, 403):
            raise Fatal(f"HTTP {st}: {scrub(err_brief(raw), key)}")
        if st >= 400:
            last = f"HTTP {st}: {scrub(err_brief(raw), key)}"
            time.sleep(1.5 * (i + 1)); continue
        try:
            code, msg, total, items = parse_resp(raw)
        except Exception:
            last = "응답을 읽지 못함: " + scrub(err_brief(raw), key)
            time.sleep(1.5 * (i + 1)); continue
        if code.strip() in ("20", "22", "29", "30", "31", "32", "33") or re.search(r"SERVICE_KEY|ACCESS_DENIED|PERMISSION_DENIED|NOT_REGISTERED|BLACKLIST", f"{code} {msg}"):
            raise Fatal(f"{code} {scrub(err_brief(raw), key)}")
        return code, msg, total, items
    raise RuntimeError(last)


def diag_nokey():
    """키 없이 한 번 불러 접속 자체가 되는지(해외 IP 차단 여부) 본다"""
    try:
        st, body = get({"sggCd": "11350", "numOfRows": 1, "pageNo": 1, "type": "json"}, timeout=30)
        return {"status": st, "brief": err_brief(body), "head": re.sub(r"\s+", " ", body)[:200]}
    except Exception as e:
        return {"status": None, "brief": type(e).__name__ + ": " + str(e)[:150]}


def parse_resp(raw):
    raw = raw.strip()
    if raw.startswith("{"):
        j = json.loads(raw)
        r = j.get("response", j)
        h, b = r.get("header", {}) or {}, r.get("body", {}) or {}
        items = (b.get("items") or {})
        items = items.get("item", []) if isinstance(items, dict) else items
        if isinstance(items, dict):
            items = [items]
        return str(h.get("resultCode", "")), str(h.get("resultMsg", "")), int(b.get("totalCount") or 0), items or []
    root = ET.fromstring(raw)
    code = root.findtext(".//resultCode") or root.findtext(".//returnReasonCode") or ""
    msg = root.findtext(".//resultMsg") or root.findtext(".//returnAuthMsg") or root.findtext(".//errMsg") or ""
    items = [{c.tag: (c.text or "") for c in it} for it in root.iter("item")]
    return code, msg, int(root.findtext(".//totalCount") or 0), items


# ---------- 형상 ----------
def nums(s):
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", s)]


def wkt_parts(s):
    """WKT → (종류, [좌표열...]) 좌표열은 [(x, y), ...]"""
    s = re.sub(r"^\s*SRID=\d+;\s*", "", s.strip(), flags=re.I)
    m = re.match(r"\s*([A-Za-z]+)\s*(?:Z|M|ZM)?\s*\((.*)\)\s*$", s, re.S)
    if not m:
        return None, []
    kind, body = m.group(1).upper(), m.group(2)
    if kind == "GEOMETRYCOLLECTION":   # 경찰청 자료는 면을 이 묶음에 담아 준다 → 안에 든 가장 넓은 종류로 본다
        B = body.upper()
        kind = "MULTIPOLYGON" if "POLYGON" in B else "MULTILINESTRING" if "LINE" in B else "MULTIPOINT"
    rings = re.findall(r"\(([^()]+)\)", "(" + body + ")") if "(" in body else [body]
    seqs = []
    for r in rings:
        v = nums(r)
        dim = 2
        # 3차원 좌표(공백 셋) 판별: 첫 좌표 묶음의 숫자 수
        first = r.split(",")[0]
        if len(nums(first)) >= 3:
            dim = len(nums(first))
        seqs.append([(v[i], v[i + 1]) for i in range(0, len(v) - dim + 1, dim)])
    return kind, [q for q in seqs if q]


def geojson_parts(s):
    g = json.loads(s)
    if g.get("type") == "Feature":
        g = g.get("geometry") or {}
    if g.get("type") == "FeatureCollection":
        out = []
        kinds = set()
        for f in g.get("features", []):
            k, p = geojson_parts(json.dumps(f))
            kinds.add(k); out += p
        return ("MULTIPOLYGON" if any("POLYGON" in (k or "") for k in kinds) else "MULTILINESTRING"), out
    t, c = (g.get("type") or "").upper(), g.get("coordinates") or []
    if t == "POINT":
        return t, [[tuple(c[:2])]]
    if t in ("LINESTRING", "MULTIPOINT"):
        return t, [[tuple(p[:2]) for p in c]]
    if t in ("POLYGON", "MULTILINESTRING"):
        return t, [[tuple(p[:2]) for p in r] for r in c]
    if t == "MULTIPOLYGON":
        return t, [[tuple(p[:2]) for p in r] for poly in c for r in poly]
    return t, []


def geom_parts(s):
    s = (s or "").strip()
    if not s:
        return None, []
    try:
        return geojson_parts(s) if s.startswith("{") else wkt_parts(s)
    except Exception:
        return None, []


def in_seoul(lat, lng, pad=0.15):
    return SEOUL[0] - pad < lat < SEOUL[1] + pad and SEOUL[2] - pad < lng < SEOUL[3] + pad


class Proj:
    """좌표계 자동 판별. 위경도면 그대로, 아니면 후보 TM 좌표계 중 서울에 떨어지는 것"""
    def __init__(self):
        self.crs, self.tr = None, None

    def detect(self, x, y):
        if in_seoul(y, x):
            self.crs = "EPSG:4326 (x=경도)"; self.tr = lambda a, b: (b, a); return True
        if in_seoul(x, y):
            self.crs = "EPSG:4326 (x=위도)"; self.tr = lambda a, b: (a, b); return True
        from pyproj import Transformer
        for code in CRS_TRY:
            t = Transformer.from_crs(code, 4326, always_xy=True)
            lng, lat = t.transform(x, y)
            if in_seoul(lat, lng, 0.02):
                self.crs = f"EPSG:{code}"; self.tr = lambda a, b, t=t: tuple(reversed(t.transform(a, b))); return True
        return False

    def __call__(self, x, y):
        if not self.tr and not self.detect(x, y):
            raise ValueError("좌표계를 알 수 없음")
        return self.tr(x, y)


def simplify(pts, tol=2.0):
    """Douglas-Peucker (위경도, 허용 오차 m)"""
    if len(pts) < 3:
        return pts
    import math
    k = math.cos(math.radians(37.55))
    def d(p, a, b):
        ax, ay, bx, by, px, py = a[1] * k, a[0], b[1] * k, b[0], p[1] * k, p[0]
        dx, dy = bx - ax, by - ay
        if dx == dy == 0:
            return math.hypot(px - ax, py - ay) * 111000
        t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
        return math.hypot(px - ax - t * dx, py - ay - t * dy) * 111000
    keep = [False] * len(pts); keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        best, bi = 0, -1
        for m in range(i + 1, j):
            dd = d(pts[m], pts[i], pts[j])
            if dd > best:
                best, bi = dd, m
        if best > tol:
            keep[bi] = True; stack += [(i, bi), (bi, j)]
    return [p for p, f in zip(pts, keep) if f]


def to_zone(it, proj, gu):
    kind, seqs = geom_parts(it.get("fturGeomVl"))
    if not seqs:
        return None
    out = []
    for q in seqs:
        ll = [proj(x, y) for x, y in q]
        ll = [(round(a, 5), round(b, 5)) for a, b in ll if in_seoul(a, b)]
        ll = simplify(ll)
        if ll:
            out.append([list(p) for p in ll])
    k = kind or ""
    if "POLYGON" in k and any(len(r) >= 3 for r in out):
        out = [r for r in out if len(r) >= 3]   # 묶음 안에 섞인 점은 뺀다
    if not out:
        return None
    t = "P" if "POLYGON" in k else "L" if "LINE" in k else "X"
    if t == "X" or (t == "P" and all(len(r) < 3 for r in out)):
        t = "X"
    allp = [p for r in out for p in r]
    ll = [round(sum(p[0] for p in allp) / len(allp), 5), round(sum(p[1] for p in allp) / len(allp), 5)]
    return {"n": (it.get("trgtFcltNm") or "").strip()[:60], "g": gu, "t": t, "c": out if t != "X" else [], "ll": ll,
            "m": (it.get("lastMdfcnDt") or "")[:10], "id": it.get("ptznMngNo") or ""}


def main():
    data = sys.argv[1] if len(sys.argv) > 1 else "data"
    key = os.environ.get("DATAGO_KEY", "").strip()
    path, ppath = os.path.join(data, "zones.json"), os.path.join(data, "zones_probe.json")
    old = {}
    if os.path.exists(path):
        for z in json.load(open(path, encoding="utf-8")).get("z", []):
            old.setdefault(z["g"], []).append(z)
    if not key:
        print("DATAGO_KEY 가 없어 건너뜁니다. 기존 파일은 그대로입니다.")
        return 0
    # Encoding 키를 넣었으면 한 번 풀어 쓴다(그대로 쓰면 urlencode 가 한 번 더 걸려 틀린 키가 됨)
    enc = "%" in key
    if enc:
        key = urllib.parse.unquote(key)
    proj = Proj()
    probe = {"v": date.today().isoformat(), "gu": {}, "kinds": {}, "types": {}, "crs": None, "samples": [], "errors": {},
             "diag": {"key": {"length": len(key), "encoded": enc}, "nokey": diag_nokey()}}
    print("진단(키 없이):", probe["diag"]["nokey"].get("status"), probe["diag"]["nokey"].get("brief"))
    zones, ok, stop = [], 0, None
    for sgg, gu in GU.items():
        if stop:
            probe["errors"][gu] = "첫 구 오류로 중단"
            zones += old.get(gu, []); continue
        items, page, err = [], 1, None
        try:
            while True:
                code, msg, total, L = fetch(key, sgg, page)
                if code and code not in ("00", "0", "000", "INFO-000", "NORMAL_CODE", "NORMAL SERVICE."):
                    if "03" in code or "없" in msg:   # 조회된 데이터 없음
                        break
                    raise RuntimeError(f"{code} {msg}"[:200])
                items += L
                if not L or len(items) >= total or len(L) < 1000:
                    break
                page += 1; time.sleep(0.3)
        except Fatal as e:
            err = str(e)[:300]
            if not ok:   # 첫 구부터 키·권한 오류면 나머지도 같으므로 멈춘다
                stop = err
        except Exception as e:
            err = str(e)[:300]
        if err:
            probe["errors"][gu] = err
            zones += old.get(gu, [])   # 실패한 구는 이전 데이터 유지
            print(f"{gu}: 실패 - {err}"); continue
        ok += 1
        kids = [it for it in items if str(it.get("fcltTypeCd", "")).strip() == "1" and str(it.get("useYn", "Y")).upper() != "N"]
        for it in items:
            probe["types"][str(it.get("fcltTypeCd"))] = probe["types"].get(str(it.get("fcltTypeCd")), 0) + 1
        got, bad = [], 0
        for it in kids:
            k, _ = geom_parts(it.get("fturGeomVl"))
            probe["kinds"][k or "없음/알수없음"] = probe["kinds"].get(k or "없음/알수없음", 0) + 1
            if len(probe["samples"]) < 3 and it.get("fturGeomVl"):
                probe["samples"].append({"gu": gu, "name": it.get("trgtFcltNm"), "geom": str(it.get("fturGeomVl"))[:200], "fields": sorted(it.keys())})
            try:
                z = to_zone(it, proj, gu)
            except Exception:
                z = None
            if z:
                got.append(z)
            else:
                bad += 1
        probe["gu"][gu] = {"all": len(items), "kids": len(kids), "ok": len(got), "noGeom": bad}
        zones += got
        print(f"{gu}: 전체 {len(items)} · 어린이 {len(kids)} · 형상 {len(got)}")
        time.sleep(0.3)
    probe["crs"] = proj.crs
    if stop:
        probe["stopped"] = stop
    json.dump(probe, open(ppath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not ok:
        print("모든 구를 받지 못했습니다. zones.json 은 그대로 둡니다.")
        return 0
    zones.sort(key=lambda z: (z["g"], z["n"]))
    out = {"v": date.today().isoformat(), "src": "경찰청 보호구역 통합관리시스템(공공데이터포털)", "crs": proj.crs, "z": zones}
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"저장: {len(zones)}곳 → {path} ({os.path.getsize(path) // 1024} KB), 좌표계 {proj.crs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
