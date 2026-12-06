// 주변 주차장 실시간 빈자리 — 서울 열린데이터광장 「서울시 공영주차장 안내 정보」(GetParkingInfo) 중계
// 인증키는 브라우저에 노출하지 않도록 Supabase 비밀값(SEOUL_KEY)으로만 보관한다.
// 배포: Supabase 대시보드 > Edge Functions > 새 함수 "parking-live"에 이 코드 붙여넣기,
//       "Verify JWT" 끄기, Edge Functions > Secrets 에 SEOUL_KEY(열린데이터광장 인증키) 추가.
// 호출: GET /functions/v1/parking-live?lat=37.65&lng=127.06&r=500&gu=노원구   (gu: 좌표 없는 주차장을 그 구만 주소로 찾음)
//       GET /functions/v1/parking-live?lat=37.65&lng=127.06&diag=1            (진단: 칸 이름·좌표 유무)
//   → { at: 받은 시각, lots: [{ n 이름, ll [위도,경도], tot 총면수, now 현재 주차대수, at 갱신 시각, live 실시간 연계 여부, a 주소 }] }
// 서울 전체 목록을 3분 동안 함수 안에 저장해 두고 반경 안만 잘라 준다(호출 한도·속도).

const KEY = Deno.env.get("SEOUL_KEY") ?? "";
const ORIGINS = (Deno.env.get("ALLOWED_ORIGINS") ?? "*").split(",").map((s) => s.trim());

function cors(req: Request): Record<string, string> {
  const o = req.headers.get("origin") ?? "";
  const allow = ORIGINS.includes("*") ? "*" : ORIGINS.includes(o) ? o : ORIGINS[0];
  return {
    "Access-Control-Allow-Origin": allow,
    "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info",
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Vary": "Origin",
  };
}

type Lot = { n: string; ll: [number, number] | null; tot: number; now: number; at: string; live: boolean; a: string };
const KAKAO = Deno.env.get("KAKAO_REST_KEY") ?? "";   // 좌표가 없는 주차장은 주소로 좌표를 찾는다(car-route 와 같은 비밀값)
const num = (v: unknown) => { const n = Number(String(v ?? "").replace(/,/g, "")); return Number.isFinite(n) ? n : 0; };
const str = (v: unknown) => (v == null ? "" : String(v).trim());
const hide = (s: string) => (KEY ? s.split(KEY).join("***") : s);

// 도배 방지: IP 하나가 1분에 40번
const hits = new Map<string, number[]>();
function limited(ip: string): boolean {
  const now = Date.now(), L = (hits.get(ip) ?? []).filter((t) => now - t < 60e3);
  L.push(now); hits.set(ip, L);
  if (hits.size > 5000) hits.clear();
  return L.length > 40;
}

// 열린데이터광장은 8088 포트 http 가 기본, https 도 되면 그쪽을 먼저(되는 쪽을 기억해 앞에 둔다)
let BASES = ["https://openapi.seoul.go.kr:8088", "http://openapi.seoul.go.kr:8088"];
async function page(from: number, to: number) {
  let last: unknown;
  for (const base of BASES) {
    try {
      const r = await fetch(`${base}/${encodeURIComponent(KEY)}/json/GetParkingInfo/${from}/${to}/`, { signal: AbortSignal.timeout(12000) });
      if (!r.ok) { last = "HTTP " + r.status; continue; }
      const j = await r.json();
      const body = j?.GetParkingInfo;
      const code = str(body?.RESULT?.CODE ?? j?.RESULT?.CODE);
      if (!body) throw new Error("api:" + code + " " + str(j?.RESULT?.MESSAGE));
      if (code && code !== "INFO-000") {
        if (code === "INFO-200") return { total: 0, rows: [] as Record<string, unknown>[] };   // 데이터 없음
        throw new Error("api:" + code + " " + str(body?.RESULT?.MESSAGE));
      }
      if (base !== BASES[0]) BASES = [base, ...BASES.filter((x) => x !== base)];
      return { total: num(body.list_total_count), rows: (body.row ?? []) as Record<string, unknown>[] };
    } catch (e) {
      if (String(e).includes("api:")) throw e;
      last = e;
    }
  }
  throw new Error("upstream " + String(last));
}

let cache: { t: number; lots: Lot[] } | null = null, loading: Promise<Lot[]> | null = null, rawRows: Record<string, unknown>[] = [];
const okLL = (la: number, lo: number) => la > 37.4 && la < 37.72 && lo > 126.75 && lo < 127.2;
// 주소 → 좌표(카카오 로컬, 인스턴스 메모리에 계속 저장)
const geo = new Map<string, [number, number] | null>();
async function geocode(addr: string): Promise<[number, number] | null> {
  if (geo.has(addr)) return geo.get(addr)!;
  if (!KAKAO || !addr) return null;
  let v: [number, number] | null = null;
  try {
    const q = /^서울/.test(addr) ? addr : "서울 " + addr;
    const r = await fetch("https://dapi.kakao.com/v2/local/search/address.json?size=1&query=" + encodeURIComponent(q), { headers: { Authorization: "KakaoAK " + KAKAO }, signal: AbortSignal.timeout(6000) });
    const d = (await r.json())?.documents?.[0];
    if (d && okLL(+d.y, +d.x)) v = [+(+d.y).toFixed(6), +(+d.x).toFixed(6)];
  } catch { return null; }   // 실패는 저장하지 않고 다음에 다시
  if (geo.size > 20000) geo.clear();
  geo.set(addr, v);
  return v;
}
async function all(): Promise<Lot[]> {
  if (cache && Date.now() - cache.t < 180e3) return cache.lots;
  if (loading) return loading;
  loading = (async () => {
    const rows: Record<string, unknown>[] = [];
    const first = await page(1, 1000);
    rows.push(...first.rows);
    for (let s = 1001; s <= Math.min(first.total, 10000); s += 1000) rows.push(...(await page(s, s + 999)).rows);
    // 같은 주차장(PKLT_CD)이 여러 줄로 오면 면수·주차대수를 합친다
    const by = new Map<string, Lot>();
    rawRows = rows;
    for (const r of rows) {
      const la = num(r.LAT ?? r.LATITUDE), lo = num(r.LOT ?? r.LNG ?? r.LONGITUDE), has = okLL(la, lo);
      const code = str(r.PKLT_CD) || str(r.PKLT_NM) + "|" + str(r.ADDR);
      const live = str(r.PRK_STTS_YN) === "1" || str(r.PRK_STTS_YN).toUpperCase() === "Y";
      const cur = by.get(code);
      const at = str(r.NOW_PRK_VHCL_UPDT_TM);
      if (cur) { cur.tot += num(r.TPKCT); cur.now += num(r.NOW_PRK_VHCL_CNT); cur.live ||= live; if (at > cur.at) cur.at = at; continue; }
      by.set(code, { n: str(r.PKLT_NM), ll: has ? [+la.toFixed(6), +lo.toFixed(6)] : geo.get(str(r.ADDR)) ?? null, tot: num(r.TPKCT), now: num(r.NOW_PRK_VHCL_CNT), at, live, a: str(r.ADDR) });
    }
    const lots = [...by.values()];
    cache = { t: Date.now(), lots };
    return lots;
  })().finally(() => { loading = null; });
  return loading;
}

function hav(a: [number, number], b: [number, number]) {
  const R = Math.PI / 180, dl = (b[0] - a[0]) * R, dn = (b[1] - a[1]) * R;
  const h = Math.sin(dl / 2) ** 2 + Math.cos(a[0] * R) * Math.cos(b[0] * R) * Math.sin(dn / 2) ** 2;
  return 2 * 6371000 * Math.asin(Math.sqrt(h));
}

Deno.serve(async (req) => {
  const h = { ...cors(req), "Content-Type": "application/json; charset=utf-8" };
  const out = (v: unknown, status = 200, extra: Record<string, string> = {}) => new Response(JSON.stringify(v), { status, headers: { ...h, ...extra } });
  if (req.method === "OPTIONS") return new Response(null, { headers: h });
  if (!KEY) return out({ error: "no_key" }, 500);
  const ip = req.headers.get("x-forwarded-for")?.split(",")[0].trim() ?? "";
  if (limited(ip)) return out({ error: "rate" }, 429);

  const u = new URL(req.url);
  const lat = num(u.searchParams.get("lat")), lng = num(u.searchParams.get("lng"));
  const r = Math.min(Math.max(num(u.searchParams.get("r")) || 500, 100), 1500);
  if (!(lat > 37.4 && lat < 37.72 && lng > 126.75 && lng < 127.2)) return out({ error: "bad_point" }, 400);
  const gu = (u.searchParams.get("gu") ?? "").trim().slice(0, 10);
  try {
    const L = await all();
    if (u.searchParams.get("diag")) {   // 진단: 실제 칸 이름·좌표 유무(공개 데이터만, 키 없음)
      const keys = Object.keys(rawRows[0] ?? {});
      const cnt = (f: (x: Record<string, unknown>) => unknown) => { const c: Record<string, number> = {}; for (const x of rawRows) { const k = str(f(x)); c[k] = (c[k] ?? 0) + 1; } return Object.fromEntries(Object.entries(c).slice(0, 12)); };
      return out({ rows: rawRows.length, lots: L.length, withLL: L.filter((l) => l.ll).length, keys, stts: cnt((x) => x.PRK_STTS_YN), sample: rawRows.slice(0, 2), kakao: !!KAKAO });
    }
    // 좌표가 없는 주차장: 요청한 구의 것만 주소로 좌표 찾기(동시에 8개, 한 번에 최대 80곳)
    if (gu) {
      const need = L.filter((l) => !l.ll && l.a.includes(gu) && !geo.has(l.a)).slice(0, 80);
      for (let i = 0; i < need.length; i += 8) await Promise.all(need.slice(i, i + 8).map(async (l) => { l.ll = await geocode(l.a); }));
      for (const l of L) if (!l.ll && geo.get(l.a)) l.ll = geo.get(l.a)!;
    }
    const lots = L.filter((l) => l.ll && hav([lat, lng], l.ll) <= r + 50);
    return out({ at: new Date(cache?.t ?? Date.now()).toISOString(), lots }, 200, { "Cache-Control": "public, max-age=60" });
  } catch (e) {
    return out({ error: String(e).includes("api:") ? "api" : "upstream", msg: hide(String(e)).slice(0, 200) }, 502);
  }
});
