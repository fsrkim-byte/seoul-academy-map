"""캐시(cache_geo/cache_place)와 서울 전체 목록으로 사이트용 구별 파일을 만든다.

사용법: python3 build_site_data.py ALL_JSON DATA_DIR
  결과: DATA_DIR/gu/<구>.json, DATA_DIR/meta.json
  수집이 끝나지 않았어도 실행할 수 있다(좌표·카카오 정보가 없는 곳은 비워 둔다).
"""
import json, os, re, sys, datetime

all_json, data_dir = sys.argv[1], sys.argv[2]
rows = json.load(open(all_json))
src_meta = json.load(open(os.path.join(os.path.dirname(all_json), "meta.json")))
L = lambda n: json.load(open(os.path.join(data_dir, n))) if os.path.exists(os.path.join(data_dir, n)) else {}
geo, place, centers = L("cache_geo.json"), L("cache_place.json"), L("centers.json")


def road_key(addr):
    m = re.match(r"(\S+구)\s+(\S+)\s+([0-9]+(?:-[0-9]+)?)", addr)
    return " ".join(m.groups()) if m else None


by_gu, gus = {}, {}
for r in rows:
    ll = geo.get(road_key(r[5]) or "")
    p = place.get(r[0]) or {}
    kk = None
    if p.get("id"):
        kk = {"id": p["id"], "url": p["url"].replace("http://", "https://"), "name": p["name"], "phone": p["phone"],
              "cat": p["cat"], "road": p.get("road", ""), "addr": p.get("addr", "")}
    rec = r[:16] + [ll, kk, 1 if r[0] in place else 0]
    if re.fullmatch(r"0\d{1,2}-?0{3,4}-?0{4}", rec[6] or ""):
        rec[6] = ""
    if not rec[4]:   # 동이 비어 있으면 주소 괄호나 카카오 지번 주소에서 채운다
        m = re.search(r"\((\S+?(?:동|가)\d*)[,)]", r[5]) or (kk and re.match(r"서울\S*\s+\S+구\s+(\S+?(?:동|가)\d*)\s", kk["addr"] + " "))
        if m:
            rec[4] = m.group(1)
    if not rec[6] and kk and kk["phone"]:
        rec[6] = kk["phone"]
    by_gu.setdefault(r[3], []).append(rec)
    g = gus.setdefault(r[3], {"n": 0, "ok": 0, "geo": 0, "checked": 0, "dongs": {}})
    g["n"] += 1
    g["ok"] += bool(kk)
    g["geo"] += bool(ll)
    g["checked"] += r[0] in place
    if rec[4]:
        g["dongs"][rec[4]] = g["dongs"].get(rec[4], 0) + 1

os.makedirs(os.path.join(data_dir, "gu"), exist_ok=True)
for gu, recs in by_gu.items():
    recs.sort(key=lambda x: (x[4], x[1]))
    with open(os.path.join(data_dir, "gu", gu + ".json"), "w") as f:
        f.write("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in recs) + "\n]\n")

# 구 중심(좌표 평균)
for gu, recs in by_gu.items():
    pts = [x[16] for x in recs if x[16]]
    gus[gu]["center"] = [round(sum(p[0] for p in pts) / len(pts), 5), round(sum(p[1] for p in pts) / len(pts), 5)] if pts else None
    gus[gu]["dongs"] = dict(sorted(gus[gu]["dongs"].items(), key=lambda kv: -kv[1]))

meta = {k: src_meta[k] for k in ("source", "subjects", "grades", "sourceLoadDate") if k in src_meta}
meta.update({
    "columns": src_meta["columns"][:16] + ["ll", "kakao", "checked"],
    "gus": dict(sorted(gus.items())),
    "presets": {k: v[:2] for k, v in centers.items()},
    "total": len(rows),
    "kakao": sum(g["ok"] for g in gus.values()),
    "checked": sum(g["checked"] for g in gus.values()),
    "verifiedAt": datetime.date.today().isoformat(),
})
json.dump(meta, open(os.path.join(data_dir, "meta.json"), "w"), ensure_ascii=False, indent=1)
print(f"구 {len(by_gu)}개 · 전체 {len(rows)} · 좌표 {sum(g['geo'] for g in gus.values())} · 대조 {meta['checked']} · 확인 {meta['kakao']}")
