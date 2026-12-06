"""서울시교육청 「학원·교습소 교습비 등 정보공개」(매년 1월 1일 기준, 엑셀)로 반별 교습비를 붙인다.

사용법:
  python3 scripts/build_fees.py --fetch XLS_DIR          # 교육청 게시판에서 가장 최근 기준일 파일을 XLS_DIR에 내려받기
  python3 scripts/build_fees.py XLS_DIR data             # data/fees/<구>.json 생성 + data/gu/<구>.json 의 빈 수강료 칸 채우기

필요: pip install xlrd
출처: https://buseo.sen.go.kr/buseo/bu14/user/bbs/BD_selectBbsList.do?q_bbsSn=1328 (공공데이터포털 3044370, 이용허락 제한 없음)
설립자·교습자 성명 칸은 개인정보라 읽지 않는다.
"""
import collections, glob, html, json, os, re, sys, urllib.request

BOARD = "https://buseo.sen.go.kr/buseo/bu14/user/bbs/"
MAX_CLASSES = 60
# build_data.py 와 같은 학년 규칙
GRADES = ["유아", "초등저", "초등고", "중등", "고등", "성인"]
G_RE = {k: re.compile(v) for k, v in {
    "유아": r"유아|유치|미취학|[4-7]세|키즈|kids|kinder",
    "초등저": r"초등\s*\(?저|초\s*[1-3]|저학년|초저|초등\s*[1-3]|초등부|초등(?!\s*\(?고)|초[\s·]|어린이",
    "초등고": r"초등\s*\(?고|초\s*[4-6]|고학년|초고|초등\s*[4-6]|초등부|초등(?!\s*\(?저)",
    "중등": r"중등|중학|중\s*[1-3]|예비\s*중|중고등|중·고",
    "고등": r"고등|고\s*[1-3](?!급)|예비\s*고|수능|중고등|중·고|입시|재수",
    "성인": r"성인|일반인|재수|편입|고시|공무원|자격|대학생|직장인|어학\(성인\)",
}.items()}


def get(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (academy-map data build)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    s = get(BOARD + "BD_selectBbsList.do?q_bbsSn=1328").decode("utf-8", "ignore")
    posts = [(html.unescape(m.group(1)), re.sub(r"\s+", " ", re.sub("<.*?>", "", m.group(2))).strip())
             for m in re.finditer(r'href="(BD_selectBbs\.do\?[^"]*q_bbsDocNo=\d+)"[^>]*>(.*?)</a>', s, re.S)]
    posts = [(u, t) for u, t in posts if "교습비" in t and "기준" in t]
    years = sorted({re.search(r"(20\d\d)\s*\.\s*1\s*\.\s*1", t).group(1) for u, t in posts if re.search(r"(20\d\d)\s*\.\s*1\s*\.\s*1", t)})
    if not years:
        sys.exit("게시판에서 교습비 정보공개 글을 찾지 못했습니다")
    y = years[-1]
    n = 0
    for u, t in posts:
        if not re.search(y + r"\s*\.\s*1\s*\.\s*1", t):
            continue
        p = get(BOARD + u).decode("utf-8", "ignore")
        for m in sorted(set(re.findall(r"ND_fileDownload\.do\?q_fileSn=\d+&amp;q_fileId=[a-f0-9-]+", p))):
            n += 1
            with open(os.path.join(out_dir, f"{y}_{n:02d}.xls"), "wb") as f:
                f.write(get("https://buseo.sen.go.kr/component/file/" + html.unescape(m)))
    print(f"{y}년 1월 1일 기준 파일 {n}개를 받았습니다")


def read_rows(xls_dir):
    import xlrd
    rows = []
    for f in sorted(glob.glob(os.path.join(xls_dir, "*.xls"))):
        b = xlrd.open_workbook(f, on_demand=True)
        for sh in b.sheets():
            hdr = None
            for r in range(sh.nrows):
                v = sh.row_values(r)
                if hdr is None:
                    if v and str(v[0]).strip() in ("학원명", "교습소명"):
                        hdr = [str(x).strip() for x in v]
                    continue
                if not str(v[0]).strip():
                    continue
                d = {k: x for k, x in zip(hdr, v) if "성명" not in k}   # 개인정보 칸 제외
                d["_kind"] = "교습소" if hdr[0] == "교습소명" else "학원"
                rows.append(d)
            b.unload_sheet(sh.name)
    return rows


norm = lambda s: re.sub(r"[\s()（）·.,\-]", "", str(s))
digits = lambda s: re.sub(r"\D", "", str(s))


def num(x):
    try:
        return float(str(x).replace(",", "") or 0)
    except ValueError:
        return 0.0


def road(a):
    a = re.sub(r"^서울특별시\s*", "", str(a))
    m = re.match(r"(\S+구)\s+(\S+?(?:로|길)(?:\s*\d+[가-힣]?길)?)\s*(\d+(?:-\d+)?)", a)
    return (m.group(1), re.sub(r"\s", "", m.group(2)), m.group(3)) if m else None


def unit(a):
    t = re.sub(r"\(.*?\)", "", str(a))
    h, f = re.findall(r"(\d+)\s*호", t), re.findall(r"(\d+)\s*층", t)
    return (h[-1] if h else "") + "/" + (f[0] if f else "")


def months(p):
    """'1개월 0일' → 1.0, '0개월 7일' → 0.23, 없으면(교습소) 1.0"""
    m = re.match(r"\s*(\d+)\s*개월\s*(\d+)\s*일", str(p or ""))
    if not m:
        return 1.0
    v = int(m.group(1)) + int(m.group(2)) / 30
    return round(v, 2) if v > 0 else 1.0


def build(xls_dir, data_dir):
    rows = read_rows(xls_dir)
    grp = collections.OrderedDict()
    for r in rows:
        nm = r.get("학원명") or r.get("교습소명")
        ad = str(r.get("학원주소") or r.get("교습소주소") or "").strip()
        grp.setdefault((norm(nm), ad), []).append(r)
    A = [{"n": n, "a": a, "rd": road(a), "u": unit(a), "tel": digits(L[0].get("전화번호")), "k": L[0]["_kind"], "L": L}
         for (n, a), L in grp.items()]
    by_road, by_name = collections.defaultdict(list), collections.defaultdict(list)
    for x in A:
        by_road[x["rd"]].append(x)
        by_name[x["n"]].append(x)

    gus = sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(data_dir, "gu", "*.json")))
    match, how = {}, collections.Counter()
    for g in gus:
        for m in json.load(open(os.path.join(data_dir, "gu", g + ".json"), encoding="utf-8")):
            rd = road("서울특별시 " + m[5])
            C = by_road.get(rd, []) if rd else []
            n, t, u = norm(m[1]), digits(m[6]), unit(m[5])
            pick = None
            for lab, f in (("name", lambda x: x["n"] == n),
                           ("tel", lambda x: len(t) >= 8 and x["tel"] == t),
                           ("namepart", lambda x: (x["n"] in n or n in x["n"]) and x["k"] == m[2]),
                           ("unit", lambda x: u != "/" and x["u"] == u and x["k"] == m[2])):
                c = [x for x in C if f(x)]
                if len(c) == 1:
                    pick = (c[0], lab)
                    break
            if not pick and len(by_name.get(n, [])) == 1:
                pick = (by_name[n][0], "nameonly")
            if pick:
                match[m[0]] = (g, pick[0], pick[1])
    # 파일의 한 곳이 우리 쪽 여러 곳에 붙으면, 이름·전화로 맞은 것만 남긴다
    users = collections.defaultdict(list)
    for aid, (g, x, lab) in match.items():
        users[id(x)].append(aid)
    for ids in users.values():
        if len(ids) > 1:
            strong = [i for i in ids if match[i][2] in ("name", "tel")]
            for i in ids:
                if i not in strong[:1]:
                    match.pop(i)
    for v in match.values():
        how[v[2]] += 1

    out = collections.defaultdict(dict)
    for aid, (g, x, lab) in match.items():
        cls, seen = [], set()
        for r in x["L"]:
            name = re.sub(r"\s+", " ", str(r.get("교습과목(반)") or r.get("교습과정") or "")).strip()[:40]
            tot = num(r.get("총교습비")) or num(r.get("교습비"))
            mon, mins, cap = months(r.get("교습기간")), int(num(r.get("총교습시간(분)"))), int(num(r.get("정원")))
            key = (name, tot, mins, mon)
            if not name or tot <= 0 or key in seen:
                continue
            seen.add(key)
            cls.append([name, int(tot), mins, mon, cap])
        if not cls:
            continue
        cls.sort(key=lambda c: (c[3] != 1.0, c[1]))
        veh = max(num(r.get("차량비")) for r in x["L"])
        rec = {"c": cls[:MAX_CLASSES]}
        if len(cls) > MAX_CLASSES:
            rec["more"] = len(cls) - MAX_CLASSES
        if veh > 0:
            rec["v"] = int(veh)
        t = max(int(num(r.get("강사수"))) for r in x["L"])
        if t > 0:
            rec["t"] = t
        ex = {k: int(max(num(r.get(k)) for r in x["L"])) for k in ("모의고사비", "재료비", "급식비")}
        ex = {k: v for k, v in ex.items() if v > 0}
        if ex:
            rec["x"] = ex
        out[g][aid] = rec

    os.makedirs(os.path.join(data_dir, "fees"), exist_ok=True)
    filled = grades = 0
    # 지난번에 이 스크립트가 채운 칸(교습비·학년)은 비운 것으로 보고 새 파일로 다시 채운다
    mark_p = os.path.join(data_dir, "fees", "_filled.json")
    prev = json.load(open(mark_p, encoding="utf-8")) if os.path.exists(mark_p) else {"fee": [], "grades": []}
    prev_fee, prev_gr = set(prev.get("fee", [])), set(prev.get("grades", []))
    mark = {"fee": [], "grades": []}
    for g in gus:
        with open(os.path.join(data_dir, "fees", g + ".json"), "w", encoding="utf-8") as f:
            json.dump(out.get(g, {}), f, ensure_ascii=False, separators=(",", ":"))
        # NEIS 수강료(10번 칸)가 비어 있으면 1개월 단위 반의 교습비로 채운다(사이트의 월 교습비 범위·비교·환불 계산이 그대로 동작)
        p = os.path.join(data_dir, "gu", g + ".json")
        rows_g = json.load(open(p, encoding="utf-8"))
        for r in rows_g:
            rec = out.get(g, {}).get(r[0])
            if r[0] in prev_fee:
                r[10] = ""
            if r[0] in prev_gr:
                r[14] = []
            if r[10] or not rec:
                continue
            if not r[14] and rec:   # 학년이 비어 있으면 반 이름(초등·중등·고등 …)에서 추정
                gt = re.sub(r"기초|최초|초급|초견|초코|초크", " ", " ".join(c[0] for c in rec["c"]))
                gr = [k for k in GRADES if G_RE[k].search(gt)]
                if gr:
                    r[14] = gr
                    grades += 1
                    mark["grades"].append(r[0])
            if r[10] or not rec:
                continue
            # 목록 파일은 가볍게: 1개월 반의 서로 다른 가격 중 최저·최고를 먼저 넣고 120자까지(전체 표는 data/fees)
            mon = [c for c in rec["c"] if c[3] == 1.0]
            uniq = list({c[1]: c for c in sorted(mon, key=lambda c: c[1])}.values())
            order = uniq[:1] + uniq[-1:] + uniq[1:-1] if len(uniq) > 1 else uniq
            parts, n = [], 0
            for c in order:
                s = f"{c[0].replace(':', ' ').replace(',', ' ')}:{c[1]}"
                if parts and n + len(s) + 2 > 120:
                    break
                parts.append(s)
                n += len(s) + 2
            if parts:
                r[10] = ", ".join(parts)
                filled += 1
                mark["fee"].append(r[0])
        with open(p, "w", encoding="utf-8") as f:
            f.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows_g) + "\n]\n")
    with open(mark_p, "w", encoding="utf-8") as f:
        json.dump(mark, f, separators=(",", ":"))
    meta_p = os.path.join(data_dir, "meta.json")
    meta = json.load(open(meta_p, encoding="utf-8"))
    meta["feesSource"] = os.path.basename(sorted(glob.glob(os.path.join(xls_dir, "*.xls")))[0])[:4] + "-01-01"
    with open(meta_p, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    print(f"교육청 파일 {len(A)}곳 · 매칭 {len(match)}곳 {dict(how)} · 반별 교습비 {sum(len(v) for v in out.values())}곳 · 빈 수강료 채움 {filled}곳 · 학년 채움 {grades}곳 · 차량비 {sum(1 for v in out.values() for r in v.values() if 'v' in r)}곳")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--fetch":
        fetch(sys.argv[2])
    elif len(sys.argv) == 3:
        build(sys.argv[1], sys.argv[2])
    else:
        sys.exit(__doc__)
