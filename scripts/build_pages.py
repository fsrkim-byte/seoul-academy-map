#!/usr/bin/env python3
"""검색엔진용 동·과목별 정적 페이지.

data/gu, data/meta.json, data/schoolinfo.json(있으면)으로 아래를 만든다.
    p/index.html                 서울 구 목록
    p/<구>/index.html            구 요약(동 목록, 과목별 학원 수, 시간당 교습비 중간값)
    p/<구>/<과목>.html           구 × 과목 학원 목록(동별)
    p/<구>/<동>.html             동 요약 + 과목별 학원 목록 + 동네 학교
    p/<구>/<동>-<과목>.html      동 × 과목(학원 8곳 이상만)
    sitemap.xml, robots.txt
build_report.py(시간당 교습비) 다음에 실행. 실행할 때마다 p/ 를 새로 만든다.

    python3 scripts/build_pages.py .
"""
import glob
import html
import json
import os
import shutil
import statistics
import sys
import urllib.parse

BASE = "https://fsrkim-byte.github.io/seoul-academy-map/"   # index.html 의 PUBLIC_URL 과 같게
SITE = "아이안심맵"
BAND = {"초등저": "초등", "초등고": "초등", "중등": "중등", "고등": "고등"}
BANDS = ["초등", "중등", "고등"]
GR_LB = {"유아": "유아", "초등저": "초등", "초등고": "초등", "중등": "중등", "고등": "고등", "성인": "성인"}
PH_MIN_N, DS_MIN = 5, 8
SKIP_SUBJ = {"독서실"}

e = lambda s: html.escape(str(s), quote=True)
q = lambda s: urllib.parse.quote(str(s), safe="")
won = lambda v: f"{v / 10000:.1f}만 원".replace(".0만", "만") if v >= 10000 else f"{v:,}원"


def median100(v):
    return int(round(statistics.median(v) / 100) * 100)


def page(path, title, desc, crumbs, body, depth):
    up = "../" * depth
    canon = BASE + "/".join(q(x) for x in path.split("/"))
    bc = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": BASE + "/".join(q(x) for x in u.split("/"))}
        for i, (n, u) in enumerate(crumbs)]}
    nav = " › ".join(f'<a href="{up}{"/".join(q(x) for x in u.split("/"))}">{e(n)}</a>' for n, u in crumbs[:-1]) + f" › <span>{e(crumbs[-1][0])}</span>"
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(canon)}"><meta property="og:type" content="website"><meta property="og:site_name" content="{SITE}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{e(canon)}">
<link rel="stylesheet" href="{up}p/p.css">
<script src="{up}ph.js" defer></script>
<script type="application/ld+json">{json.dumps(bc, ensure_ascii=False).replace("<", "\\u003c")}</script>
</head><body><header><a class="logo" href="{up}index.html">📍 {SITE}</a><nav>{nav}</nav></header><main>
{body}
</main><footer><p>출처: 서울특별시교육청 학원·교습소 등록 정보(NEIS), 반별 교습비 신고 정보, 학교알리미 공시. 위치·운영 확인은 카카오 로컬.</p>
<p>{SITE}은 공공데이터로 만든 민간 서비스입니다. 정부·교육청이 운영하는 공식 서비스가 아니고, 등록·결제 전에는 학원에 꼭 확인하세요.</p></footer></body></html>
"""


def acad_li(a, up, gu):
    tags = []
    if a["kakao"]:
        tags.append('<span class="ok">운영 확인</span>')
    gr = list(dict.fromkeys(GR_LB[g] for g in a["grades"] if g in GR_LB))
    meta = " · ".join(x for x in [a["type"], "·".join(gr), "·".join(s for s in a["subj"] if s not in SKIP_SUBJ)] if x)
    ph = f" · 시간당 약 {won(a['ph'])}" if a["ph"] else ""
    addr = a["addr"].replace(gu + " ", "", 1)
    return (f'<li><a href="{up}index.html?a={q(a["id"])}&amp;g={q(gu)}">{e(a["name"])}</a>{"".join(tags)}'
            f'<span>{e(meta)}{e(ph)}</span><span class="ad">{e(addr)}</span></li>')


def fee_table(rows, seoul, only=None):
    g = {}
    for a in rows:
        if not a["ph"]:
            continue
        for s in a["subj"]:
            for b in {BAND[x] for x in a["grades"] if x in BAND}:
                g.setdefault((s, b), []).append(a["ph"])
    subj = [s for s in ([only] if only else ["국어", "영어", "수학", "과학", "논술·독서", "사회·역사"]) if any(len(g.get((s, b), [])) >= PH_MIN_N for b in BANDS)]
    if not subj:
        return ""
    def cell(s, b):
        v = g.get((s, b), [])
        if len(v) < PH_MIN_N:
            return "<td>—</td>"
        md, se = median100(v), seoul.get(f"{s}|{b}")
        cmp = ""
        if se:
            d = round((md / se[0] - 1) * 100)
            cmp = "<small>서울과 비슷</small>" if abs(d) < 5 else f"<small>서울보다 {abs(d)}% {'높음' if d > 0 else '낮음'}</small>"
        return f"<td><b>{won(md)}</b>{cmp}</td>"
    return ("<h2>시간당 교습비 중간값</h2><table><thead><tr><th></th>" + "".join(f"<th>{b}</th>" for b in BANDS) + "</tr></thead><tbody>"
            + "".join(f"<tr><th>{e(s)}</th>" + "".join(cell(s, b) for b in BANDS) + "</tr>" for s in subj)
            + f"</tbody></table><p class=\"note\">교육청에 신고된 반별 교습비 ÷ 수업 시간. 학원 {PH_MIN_N}곳 미만은 「—」. 실제 받는 금액과 다를 수 있습니다.</p>")


def subj_counts(rows):
    c = {}
    for a in rows:
        for s in a["subj"]:
            if s not in SKIP_SUBJ:
                c[s] = c.get(s, 0) + 1
    return sorted(c.items(), key=lambda x: -x[1])


def schools_html(sch):
    if not sch:
        return ""
    out = ["<h2>동네 학교</h2><ul class=\"sch\">"]
    for k, lb in (("초", "초등학교"), ("중", "중학교"), ("고", "고등학교")):
        v = [x for x in sch if x[1] == k]
        if v:
            out.append(f"<li><b>{lb} {len(v)}곳</b> " + ", ".join(
                f'{e(x[0])}{f" (학생 {x[9]:,}명, 학급당 {x[10]}명)" if x[9] else ""}' for x in v) + "</li>")
    out.append("</ul><p class=\"note\">학교알리미 공시 기준. 순위가 아닙니다.</p>")
    return "".join(out)


def sort_rows(rows):
    return sorted(rows, key=lambda a: (not a["kakao"], a["name"]))


def main(root):
    data = os.path.join(root, "data")
    meta = json.load(open(os.path.join(data, "meta.json"), encoding="utf-8"))
    cols = meta["columns"]
    I = {c: i for i, c in enumerate(cols)}
    seoul = meta.get("phSeoul", {})
    si_p = os.path.join(data, "schoolinfo.json")
    schools = json.load(open(si_p, encoding="utf-8"))["schools"] if os.path.exists(si_p) else []
    when = meta.get("verifiedAt", "")
    out = os.path.join(root, "p")
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    urls = []

    def write(rel, text):
        fp = os.path.join(out, *rel.split("/"))
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, "w", encoding="utf-8") as f:
            f.write(text)
        urls.append("p/" + rel)

    gu_list = []
    for gp in sorted(glob.glob(os.path.join(data, "gu", "*.json"))):
        gu = os.path.basename(gp)[:-5]
        rows = [{"id": r[I["id"]], "name": r[I["name"]], "type": r[I["type"]], "dong": r[I["dong"]], "addr": r[I["addr"]],
                 "subj": r[I["subjects"]], "grades": r[I["grades"]], "areas": r[I["areas"]] or [],
                 "kakao": bool(r[I["kakao"]]), "ph": r[I["ph"]] if len(r) > I["ph"] else 0}
                for r in json.load(open(gp, encoding="utf-8"))]
        rows = [a for a in rows if not (a["subj"] and set(a["subj"]) <= SKIP_SUBJ)]   # 독서실만 하는 곳은 뺀다
        if not rows:
            continue
        gu_list.append((gu, len(rows)))
        dongs = {}
        for a in rows:
            if a["dong"]:
                dongs.setdefault(a["dong"], []).append(a)
        dong_sorted = sorted(dongs.items(), key=lambda x: -len(x[1]))
        sc = subj_counts(rows)
        app = f"../../index.html?g={q(gu)}"
        crumbs = [("서울", "p/index.html"), (gu, f"p/{gu}/index.html")]

        # 구 × 과목
        for s, n in sc:
            v = sort_rows([a for a in rows if s in a["subj"]])
            body = [f"<h1>{e(gu)} {e(s)} 학원·교습소</h1><p class=\"lead\">{e(gu)}에 {e(s)}을 가르치는 학원·교습소 <b>{n:,}곳</b>이 서울시교육청에 등록돼 있습니다. {e(when)} 기준.</p>",
                    f'<p><a class="cta" href="{app}&amp;s={q(s)}">지도에서 {e(gu)} {e(s)} 학원 보기</a></p>']
            by = {}
            for a in v:
                by.setdefault(a["dong"] or "기타", []).append(a)
            for d, L in sorted(by.items(), key=lambda x: -len(x[1])):
                if d != "기타" and len(L) >= DS_MIN:   # 동 × 과목 페이지가 있으면 링크만
                    body.append(f'<h2>{e(d)} <small>{len(L)}곳</small></h2><p><a href="{q(d)}-{q(s)}.html">{e(d)} {e(s)} 학원 {len(L)}곳 보기</a></p>')
                else:
                    body.append(f"<h2>{e(d)} <small>{len(L)}곳</small></h2><ul class=\"ac\">" + "".join(acad_li(a, "../../", gu) for a in L) + "</ul>")
            write(f"{gu}/{s}.html", page(f"p/{gu}/{s}.html", f"{gu} {s} 학원 {n:,}곳 | {SITE}",
                                         f"서울 {gu} {s} 학원·교습소 {n:,}곳 목록. 동별로 학년, 주소, 시간당 교습비를 볼 수 있습니다.",
                                         crumbs + [(s, f"p/{gu}/{s}.html")], "\n".join(body), 2))

        # 동
        for d, L in dong_sorted:
            dsc = subj_counts(L)
            hubs = {}
            for a in L:
                for h in a["areas"]:
                    hubs[h] = hubs.get(h, 0) + 1
            top = ", ".join(f"{s} {c}곳" for s, c in dsc[:5])
            sch = [x for x in schools if x[5] == gu and x[6] == d]
            body = [f"<h1>{e(gu)} {e(d)} 학원·교습소</h1>",
                    f"<p class=\"lead\">{e(d)}에 학원·교습소 <b>{len(L):,}곳</b>이 있습니다{f' ({e(top)})' if top else ''}. {e(when)} 기준.</p>",
                    f"<p>학원가: {e(', '.join(h for h, _ in sorted(hubs.items(), key=lambda x: -x[1])[:3]))}</p>" if hubs else "",
                    f'<p><a class="cta" href="{app}&amp;d={q(d)}">지도에서 {e(d)} 학원 보기</a></p>',
                    "<h2>과목별 학원 수</h2><ul class=\"chips\">" + "".join(
                        f'<li><a href="{f"{q(d)}-{q(s)}.html" if c >= DS_MIN else "#" + q(s)}">{e(s)} {c}</a></li>' for s, c in dsc) + "</ul>",
                    fee_table(L, seoul), schools_html(sch)]
            for s, c in dsc:
                v = sort_rows([a for a in L if s in a["subj"]])
                if c < DS_MIN:
                    body.append(f'<h2 id="{e(s)}">{e(d)} {e(s)} 학원 <small>{c}곳</small></h2><ul class="ac">' + "".join(acad_li(a, "../../", gu) for a in v) + "</ul>")
                else:
                    sb = [f"<h1>{e(gu)} {e(d)} {e(s)} 학원</h1><p class=\"lead\">{e(d)}에서 {e(s)}을 가르치는 학원·교습소 <b>{c}곳</b>. {e(when)} 기준.</p>",
                          f'<p><a class="cta" href="{app}&amp;d={q(d)}&amp;s={q(s)}">지도에서 보기</a></p>',
                          fee_table(v, seoul, s).replace("<h2>시간당 교습비 중간값</h2>", f"<h2>{e(s)} 시간당 교습비 중간값</h2>"),
                          f'<h2>학원 목록</h2><ul class="ac">' + "".join(acad_li(a, "../../", gu) for a in v) + "</ul>",
                          f'<p><a href="{q(d)}.html">{e(d)} 다른 과목 보기</a> · <a href="{q(s)}.html">{e(gu)} {e(s)} 학원 전체</a></p>']
                    write(f"{gu}/{d}-{s}.html", page(f"p/{gu}/{d}-{s}.html", f"{d} {s} 학원 {c}곳 ({gu}) | {SITE}",
                                                     f"서울 {gu} {d} {s} 학원·교습소 {c}곳. 학년, 주소, 시간당 교습비 중간값을 한 번에 볼 수 있습니다.",
                                                     crumbs + [(d, f"p/{gu}/{d}.html"), (s, f"p/{gu}/{d}-{s}.html")], "\n".join(sb), 2))
            write(f"{gu}/{d}.html", page(f"p/{gu}/{d}.html", f"{d} 학원 {len(L):,}곳 · 과목별 학원과 교습비 ({gu}) | {SITE}",
                                         f"서울 {gu} {d} 학원·교습소 {len(L):,}곳. {top}. 시간당 교습비 중간값과 동네 학교도 볼 수 있습니다.",
                                         crumbs + [(d, f"p/{gu}/{d}.html")], "\n".join(x for x in body if x), 2))

        # 구
        body = [f"<h1>{e(gu)} 학원·교습소</h1><p class=\"lead\">{e(gu)}에 학원·교습소 <b>{len(rows):,}곳</b>이 있습니다. {e(when)} 기준.</p>",
                f'<p><a class="cta" href="{app}">지도에서 {e(gu)} 학원 보기</a></p>',
                "<h2>동별</h2><ul class=\"chips\">" + "".join(f'<li><a href="{q(d)}.html">{e(d)} {len(L)}</a></li>' for d, L in dong_sorted) + "</ul>",
                "<h2>과목별</h2><ul class=\"chips\">" + "".join(f'<li><a href="{q(s)}.html">{e(s)} {n}</a></li>' for s, n in sc) + "</ul>",
                fee_table(rows, seoul)]
        write(f"{gu}/index.html", page(f"p/{gu}/index.html", f"{gu} 학원 {len(rows):,}곳 · 동별·과목별 | {SITE}",
                                       f"서울 {gu} 학원·교습소 {len(rows):,}곳을 동별·과목별로 볼 수 있습니다. 시간당 교습비 중간값 포함.",
                                       crumbs[:2], "\n".join(x for x in body if x), 2))

    total = sum(n for _, n in gu_list)
    body = (f"<h1>서울 동네별 학원·교습소</h1><p class=\"lead\">서울시교육청에 등록된 학원·교습소 <b>{total:,}곳</b>을 구·동·과목별로 모았습니다. {e(when)} 기준.</p>"
            f'<p><a class="cta" href="../index.html">지도에서 보기</a></p><ul class="chips">'
            + "".join(f'<li><a href="{q(g)}/index.html">{e(g)} {n:,}</a></li>' for g, n in gu_list) + "</ul>")
    write("index.html", page("p/index.html", f"서울 동네별 학원 {total:,}곳 · 구·동·과목별 | {SITE}",
                             "서울 25개 구 학원·교습소를 동별·과목별로 찾아보세요. 교육청 등록 정보와 시간당 교습비 중간값.",
                             [("서울", "p/index.html")], body, 1))
    with open(os.path.join(out, "p.css"), "w", encoding="utf-8") as f:
        f.write(CSS)
    with open(os.path.join(root, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for u in [""] + urls:
            f.write(f"<url><loc>{html.escape(BASE + '/'.join(q(x) for x in u.split('/')) if u else BASE)}</loc>{f'<lastmod>{when}</lastmod>' if when else ''}</url>\n")
        f.write("</urlset>\n")
    with open(os.path.join(root, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nDisallow: /admin.html\nSitemap: {BASE}sitemap.xml\n")
    print(f"페이지 {len(urls)}개 · 구 {len(gu_list)}개")


CSS = """:root{--bg:#f3f5f2;--fg:#17231e;--muted:#5d6e66;--line:#d7dfd9;--link:#236a56;--card:#fff;--acc:#f2b705}
@media (prefers-color-scheme:dark){:root{--bg:#0f1613;--fg:#e5eee9;--muted:#9bafa5;--line:#2a3832;--link:#5fd0a5;--card:#161f1b}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR",sans-serif}
header{background:#12302a;color:#fff;padding:12px 16px;display:flex;flex-wrap:wrap;gap:4px 16px;align-items:center}
header a{color:#fff}.logo{font-weight:800;text-decoration:none}header nav{font-size:.85rem;opacity:.85}
main{max-width:860px;margin:0 auto;padding:16px}h1{font-size:1.5rem;margin:.4em 0}h2{font-size:1.15rem;margin:1.6em 0 .5em}h2 small{color:var(--muted);font-weight:400}
a{color:var(--link)}.lead{font-size:1.05rem}.note{font-size:.82rem;color:var(--muted)}
.cta{display:inline-block;background:var(--link);color:var(--card);padding:8px 16px;border-radius:999px;text-decoration:none;font-weight:700}
.chips{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:6px}.chips a{display:block;border:1px solid var(--line);background:var(--card);border-radius:999px;padding:4px 12px;text-decoration:none}
.ac{list-style:none;padding:0;margin:0}.ac li{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin:6px 0;display:flex;flex-wrap:wrap;gap:2px 8px;align-items:center}
.ac li a{font-weight:700}.ac li span{flex-basis:100%;font-size:.86rem;color:var(--muted)}.ac li span.ok{flex-basis:auto;font-size:.72rem;border:1px solid var(--link);color:var(--link);border-radius:6px;padding:0 6px}
.ac li .ad{font-size:.8rem}table{width:100%;border-collapse:collapse;background:var(--card)}th,td{border:1px solid var(--line);padding:6px;text-align:center}td small{display:block;color:var(--muted);font-size:.72rem}
.sch{padding-left:18px}footer{max-width:860px;margin:24px auto;padding:0 16px 32px;font-size:.8rem;color:var(--muted)}
"""

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
