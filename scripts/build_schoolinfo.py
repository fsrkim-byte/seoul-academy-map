#!/usr/bin/env python3
"""동네 학교: 학교알리미 공시정보 Open API 로 서울 초·중·고의 진로·학급 정보를 받는다.

    SCHOOLINFO_KEY=... python3 scripts/build_schoolinfo.py --probe       # 응답 칸 확인(기록 안 함)
    SCHOOLINFO_KEY=... python3 scripts/build_schoolinfo.py data          # data/schoolinfo.json 생성

인증키는 GitHub Actions 비밀값(SCHOOLINFO_KEY)으로만 넘긴다. 출력·로그에 키를 남기지 않는다.
"""
import json
import os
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
    for api in ("0", "62", "52"):
        for kind in ("03", "04"):
            for year in (None, 2025, 2024):
                j = call(api, 11350, kind, year)
                rows = j.get("list") or []
                print(f"== apiType={api} kind={kind} pbanYr={year} result={j.get('resultCode')} {j.get('resultMsg')} rows={len(rows)}")
                if rows:
                    print(json.dumps(rows[0], ensure_ascii=False)[:3000])
                    print("pbanYr values:", sorted({str(r.get('PBAN_YR') or r.get('GS_YR') or '') for r in rows}))


if __name__ == "__main__":
    if not KEY:
        raise SystemExit("SCHOOLINFO_KEY 가 없습니다")
    if sys.argv[1:] == ["--probe"]:
        probe()
    else:
        raise SystemExit("아직 probe 만 있습니다")
