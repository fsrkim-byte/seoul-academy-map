#!/usr/bin/env python3
"""동네 학교: 학교알리미 공시정보 Open API 로 서울 초·중·고의 진로·학급 정보를 받는다.

    SCHOOLINFO_KEY=... python3 scripts/build_schoolinfo.py --probe       # 응답 칸 확인(기록 안 함)
    SCHOOLINFO_KEY=... python3 scripts/build_schoolinfo.py data          # data/schoolinfo.json 생성

인증키는 GitHub Actions 비밀값(SCHOOLINFO_KEY)으로만 넘긴다. 출력·로그에 키를 남기지 않는다.
"""
import json
import os
import re
import statistics
import sys
import time
import urllib.parse
import urllib.request

KEY = os.environ.get("SCHOOLINFO_KEY", "")
URL = "https://www.schoolinfo.go.kr/openApi.do"
SGG = {"종로구": 11110, "중구": 11140, "용산구": 11170, "성동구": 11200, "광진구": 11215, "동대문구": 11230,
       "중랑구": 11260, "성북구": 11290, "강북구": 11305, "도봉구": 11320, "노원구": 11350, "은평구": 11380,
       "서대문구": 11410, "마포구": 11440, "양천구": 11470, "강서구": 11500, "구로구": 11530, "금천구": 11545,
       "영등포구": 11560, "동작구": 11590, "관악구": 11620, "서초구": 11650, "강남구": 11680, "송파구": 11710,
       "강동구": 11740}
KINDS = {"02": "초", "03": "중", "04": "고"}


def call(api, sgg, kind, year=None):
    q = {"apiKey": KEY, "apiType": api, "sidoCode": 11, "sggCode": sgg, "schulKndCode": kind}
    if year:
        q["pbanYr"] = year
    for i in range(4):
        try:
            with urllib.request.urlopen(URL + "?" + urllib.parse.urlencode(q), timeout=30) as r:
                return json.load(r)
        except Exception as e:  # 일시 오류는 다시 시도. 오류 문구에 URL(키)이 들어가지 않게 종류만 남긴다
            err = type(e).__name__
            time.sleep(2 * (i + 1))
    raise SystemExit(f"요청 실패 apiType={api} sgg={sgg} kind={kind}: {err}")


def probe():
    for api, kind, sgg, year in [("52", "03", 11680, 2026), ("52", "03", 11680, 2023), ("52", "04", 11680, 2022),
                                 ("52", "03", 11110, 2025), ("62", "03", 11350, 2026), ("51", "04", 11350, 2025)]:
        j = call(api, sgg, kind, year)
        rows = j.get("list") or []
        print(f"== apiType={api} kind={kind} sgg={sgg} pbanYr={year} result={j.get('resultCode')} {j.get('resultMsg')} rows={len(rows)}")
        if rows:
            print(json.dumps(rows[0], ensure_ascii=False)[:3000])


def hs_type(v):
    v = (v or "").replace(" ", "")
    for k, t in (("자율형사립", "자사고"), ("자율형공립", "자공고"), ("특수목적", "특목고"), ("특성화", "특성화고"), ("일반", "일반고")):
        if k in v:
            return t
    return re.sub(r"고등학교$", "고", v)


def lead_int(v):
    m = re.match(r"\s*(\d+)", str(v or ""))
    return int(m.group(1)) if m else 0


def dong_of(b):
    for f in ("SCHUL_RDNDA", "ADRES_BRKDN", "DTLAD_BRKDN"):
        for t in re.findall(r"[가-힣]+\d*(?:동|가)(?=[\s,).\d]|$)", b.get(f) or ""):
            if not t.endswith("학교"):
                return re.sub(r"(?<=[가-힣])\d+동$", "동", t)
    return ""


def build(data):
    year = time.localtime().tm_year
    out, per = [], {}
    for gu, sgg in SGG.items():
        for kc, kind in KINDS.items():
            base = call("0", sgg, kc).get("list") or []
            stat, used = {}, None
            for y in (year, year - 1):
                j = call("62", sgg, kc, y)
                if j.get("list"):
                    stat, used = {r["SCHUL_CODE"]: r for r in j["list"]}, y
                    break
            for b in base:
                if b.get("ABSCH_YN") == "Y" or b.get("BNHH_YN") == "Y" or not b.get("LTTUD"):
                    continue
                st = stat.get(b["SCHUL_CODE"], {})
                if st.get("PBAN_EXCP_YN") == "Y":
                    st = {}
                n, pc = lead_int(st.get("COL_FGR_SUM")), float(st.get("AVG_FGR_SUM") or 0)
                if pc:
                    per.setdefault(kind, []).append(pc)
                c = b.get("COEDU_SC_CODE") or ""
                coed = "공학" if "공학" in c else "남" if "남" in c else "여" if ("여" in c or "녀" in c) else ""
                out.append([b["SCHUL_NM"], kind, hs_type(b.get("HS_KND_SC_NM")) if kind == "고" else "", (b.get("FOND_SC_CODE") or "")[:1],
                            coed, gu, dong_of(b), round(float(b["LTTUD"]), 6), round(float(b["LGTUD"]), 6),
                            n, round(pc, 1), b.get("SHL_IDF_CD") or "", used or 0])
            print(gu, kind, len(base), "곳", "학생 수", used or "없음")
            time.sleep(0.2)
    out.sort(key=lambda r: (r[5], "초중고".index(r[1]), r[0]))
    res = {"columns": ["name", "kind", "hs", "fond", "coed", "gu", "dong", "lat", "lng", "students", "perClass", "id", "year"],
           "source": "학교알리미 공시정보(학교기본정보·학교 현황)",
           "built": time.strftime("%Y-%m-%d"),
           "perClassSeoul": {k: round(statistics.median(v), 1) for k, v in per.items()},
           "schools": out}
    with open(os.path.join(data, "schoolinfo.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps({k: v for k, v in res.items() if k != "schools"}, ensure_ascii=False)[:-1]
                + ',"schools":[\n' + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in out) + "\n]}\n")
    print(f"학교 {len(out)}곳 · 서울 학급당 학생 수 중간값 {res['perClassSeoul']}")


if __name__ == "__main__":
    if not KEY:
        raise SystemExit("SCHOOLINFO_KEY 가 없습니다")
    if sys.argv[1:] == ["--probe"]:
        probe()
    else:
        build(sys.argv[1] if len(sys.argv) > 1 else "data")
