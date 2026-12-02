"""NEIS 원본(neis_raw.json)을 사이트용 academies.json / meta.json 으로 변환한다.

사용법: python3 build_data.py RAW_DIR OUT_DIR
 - RAW_DIR/neis_raw.json : fetch_neis.py 결과
 - OUT_DIR/academies.json : 한 줄에 학원 하나(배열)인 JSON 배열
 - OUT_DIR/meta.json      : 컬럼 정의, 과목/학년 목록, 갱신일, 건수
"""
import json, os, re, sys, datetime, collections

raw_dir, out_dir = sys.argv[1], sys.argv[2]
rows = json.load(open(os.path.join(raw_dir, "neis_raw.json")))

SUBJECTS = [
    ("국어", r"국어|문학|문법\(국|한글|국문"),
    ("영어", r"영어|english|토익|토플|toefl|teps|텝스|toeic|잉글|어학원|리딩|파닉스|phonics|영문"),
    ("수학", r"수학|산수|연산|math|매쓰|매스|주산|셈|사고력"),
    ("과학", r"과학|물리|화학|생명|생물|지구과학|실험|science|사이언스"),
    ("사회·역사", r"사회|역사|한국사|지리|경제|윤리|history"),
    ("논술·독서", r"논술|독서|글쓰기|토론|속독|책|리딩클럽|화술|웅변|스피치"),
    ("코딩·컴퓨터", r"코딩|컴퓨터|소프트웨어|프로그래밍|로봇|sw|정보처리|it|ai|인공지능|게임"),
    ("제2외국어", r"중국어|일본어|스페인|프랑스|독일어|러시아|한자|베트남|아랍"),
    ("음악", r"음악|피아노|바이올린|첼로|성악|플룻|플루트|드럼|보컬|실용음악|기타\s*\(|오카리나|가야금|작곡|music|미디"),
    ("미술", r"미술|디자인|그림|웹툰|만화|드로잉|art|아트|공예|서예|입시미술"),
    ("체육·무용", r"체육|태권|무용|발레|댄스|수영|축구|줄넘기|검도|농구|합기|주짓수|복싱|골프|체스|바둑|스포츠|필라테스|요가|유도|펜싱|무에타이|클라이밍|스케이트"),
    ("입시·컨설팅", r"입시|컨설팅|진학|재수|편입|수능|특목|자사고|영재"),
    ("독서실", r"독서실|스터디카페"),
    ("직업·자격", r"자격|고시|공무원|미용|바리스타|조리|요리|제과|간호|회계|부동산|운전|용접|전기|세무|애견|네일|메이크업"),
]
SUBJECTS = [(n, re.compile(p, re.I)) for n, p in SUBJECTS]

GRADES = ["유아", "초등저", "초등고", "중등", "고등", "성인"]
G_RE = {
    "유아": re.compile(r"유아|유치|미취학|[4-7]세|키즈|kids|kinder"),
    "초등저": re.compile(r"초등\s*\(?저|초\s*[1-3]|저학년|초저|초등\s*[1-3]|초등부|초등(?!\s*\(?고)|초[\s·]|어린이"),
    "초등고": re.compile(r"초등\s*\(?고|초\s*[4-6]|고학년|초고|초등\s*[4-6]|초등부|초등(?!\s*\(?저)"),
    "중등": re.compile(r"중등|중학|중\s*[1-3]|예비\s*중|중고등|중·고"),
    "고등": re.compile(r"고등|고\s*[1-3](?!급)|예비\s*고|수능|중고등|중·고|입시|재수"),
    "성인": re.compile(r"성인|일반인|재수|편입|고시|공무원|자격|대학생|직장인|어학\(성인\)"),
}

def _eunhaeng(gu, dong, road):
    """중계동 은행사거리(한글비석로 x 중계로 교차로) 학원가."""
    if gu != "노원구":
        return False
    m = re.search(r"노원구\s+(\S+?)(\d+[가-힣]?길)?\s+(\d+)", road)
    if not m:
        return False
    rd, gil, no = m.group(1), m.group(2), int(m.group(3))
    if rd == "한글비석로":
        return bool(gil) or 200 <= no <= 290
    if rd == "중계로":
        return bool(gil) or 180 <= no <= 240
    if rd == "노원로" and gil in ("22길", "20길", "24길"):
        return True
    if rd == "섬밭로":
        return 240 <= no <= 300
    return False

AREAS = [("은행사거리", _eunhaeng)]

def clean(s):
    return re.sub(r"\s+", " ", (s or "").strip()).strip(" ,")

def _valid_dong(t):
    """법정동명인지: '중계동', '상계동', '문래동1가', '종로4가' 등. '가동', '상가동' 같은 건물 동은 제외."""
    if re.fullmatch(r"[가-힣]{2,5}[0-9]?동", t):
        return not re.search(r"(상가[0-9]?동|^에이동|^비동|^씨동)$", t)
    return bool(re.fullmatch(r"[가-힣]{1,5}동?[0-9]{1,2}가", t))

def dong_of(detail, road):
    for grp in reversed(re.findall(r"\(([^()]*)\)", detail or "")):
        for item in grp.split(","):
            item = item.strip()
            if _valid_dong(item) and not item.endswith("상가동"):
                return item
    return ""

def tel_of(t):
    t = clean(t)
    if not t or not re.search(r"\d{3,}", t):
        return ""
    return t

out = []
cnt = collections.Counter()
for r in rows:
    if r.get("REG_STTUS_NM") != "개원":
        continue
    name = clean(r["ACA_NM"])
    courses = clean(r.get("LE_CRSE_LIST_NM"))
    fee = clean(r.get("PSNBY_THCC_CNTNT"))
    course_nm = clean(r.get("LE_CRSE_NM"))
    realm = clean(r.get("REALM_SC_NM"))
    order = clean(r.get("LE_ORD_NM"))
    text = " ".join([name, courses, fee, course_nm, realm.replace("입시.검정 및 보습", ""), order])
    subj = [n for n, p in SUBJECTS if p.search(text)]
    if not subj and "보습" in course_nm:
        subj = ["보습(종합)"]
    gtext = " ".join([name, courses, fee, course_nm])
    grades = [g for g in GRADES if G_RE[g].search(gtext)]
    if not grades and ("직업" in realm or "성인" in course_nm or "일반인" in course_nm):
        grades = ["성인"]
    road = clean(r.get("FA_RDNMA"))
    detail = clean(r.get("FA_RDNDA"))
    dong = dong_of(detail, road)
    gu = clean(r.get("ADMST_ZONE_NM"))
    if not gu:
        m = re.search(r"서울특별시\s+(\S+구)", road)
        gu = m.group(1) if m else "기타"
    addr = re.sub(r"^서울특별시\s+", "", (road + " " + detail.lstrip(", ")).strip())
    areas = [a for a, f in AREAS if f(gu, dong, road)]
    rec = [
        r["ACA_ASNUM"],                      # 0 id
        name,                                # 1 name
        clean(r.get("ACA_INSTI_SC_NM")),     # 2 학원/교습소
        gu,                                  # 3 구
        dong,                                # 4 동
        addr,                                # 5 주소
        tel_of(r.get("FA_TELNO")),           # 6 전화
        realm,                               # 7 분야
        course_nm,                           # 8 교습과정
        courses[:200],                       # 9 교습과정목록
        fee[:300],                           # 10 수강료
        int(r.get("TOFOR_SMTOT") or 0),      # 11 정원
        clean(r.get("REG_YMD")),             # 12 등록일
        subj,                                # 13 과목
        grades,                              # 14 학년
        areas,                               # 15 상권 태그
    ]
    out.append(rec)
    cnt["total"] += 1
    cnt["tel"] += bool(rec[6])
    cnt["dong"] += bool(dong)
    cnt["subj"] += bool(subj)
    cnt["grade"] += bool(grades)
    for a in areas:
        cnt["area:" + a] += 1

road_dong = collections.defaultdict(collections.Counter)
for x in out:
    key = re.match(r"\S+\s+\S+\s+\S+", x[5])
    if key and x[4]:
        road_dong[(x[3], key.group(0))][x[4]] += 1
for x in out:
    if not x[4]:
        key = re.match(r"\S+\s+\S+\s+\S+", x[5])
        c = road_dong.get((x[3], key.group(0))) if key else None
        if c:
            x[4] = c.most_common(1)[0][0]
            cnt["dong_inferred"] += 1
cnt["dong"] = sum(1 for x in out if x[4])
out.sort(key=lambda x: (x[3], x[4], x[1]))
os.makedirs(out_dir, exist_ok=True)
with open(os.path.join(out_dir, "academies.json"), "w") as f:
    f.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out) + "\n]\n")

load = max((r.get("LOAD_DTM") or "" for r in rows), default="")
meta = {
    "source": "NEIS 교육정보개방포털 학원교습소정보 (서울특별시교육청, 개원 상태)",
    "columns": ["id", "name", "type", "gu", "dong", "addr", "tel", "realm", "course", "courses", "fee", "capacity", "regDate", "subjects", "grades", "areas"],
    "areas": [a for a, _ in AREAS],
    "subjects": [n for n, _ in SUBJECTS] + ["보습(종합)"],
    "grades": GRADES,
    "builtAt": datetime.date.today().isoformat(),
    "sourceLoadDate": load,
    "counts": dict(cnt),
}
json.dump(meta, open(os.path.join(out_dir, "meta.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(meta["counts"], ensure_ascii=False))
