// 책 찾기 — 도서관 정보나루(data4library.kr) Open API 중계
// 인증키는 브라우저에 노출하지 않도록 Supabase 비밀값(DATA4LIB_KEY)으로만 보관한다.
// 배포: Supabase 대시보드 > Edge Functions > 새 함수 "library"에 이 코드 붙여넣기,
//       "Verify JWT" 끄기, Edge Functions > Secrets 에 DATA4LIB_KEY 추가.
// 호출:
//   GET /functions/v1/library?q=검색어&p=1          책 검색(srchBooks)
//   GET /functions/v1/library?isbn=978...           서울에서 그 책을 가진 도서관(libSrchByBook, region=11)
//   GET /functions/v1/library?isbn=978...&lib=111   그 도서관의 소장·대출 가능(bookExist, 전날 기준)
// 정보나루는 IP를 등록하지 않으면 하루 500건까지라, 같은 요청은 함수 안에 저장해 두고 다시 쓴다.

const KEY = Deno.env.get("DATA4LIB_KEY") ?? "";
const ORIGINS = (Deno.env.get("ALLOWED_ORIGINS") ?? "*").split(",").map((s) => s.trim());
const DAILY = +(Deno.env.get("DATA4LIB_DAILY") ?? "450");   // 함수 인스턴스 하나가 하루에 보낼 최대 호출 수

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

// 결과 저장(인스턴스 메모리): 검색·소장 도서관은 12시간, 대출 가능은 3시간
const cache = new Map<string, { t: number; v: unknown }>();
const TTL = { q: 12 * 3600e3, isbn: 12 * 3600e3, lib: 3 * 3600e3 };
function getC(k: string, ttl: number) { const c = cache.get(k); return c && Date.now() - c.t < ttl ? c.v : undefined; }
function setC(k: string, v: unknown) { if (cache.size > 3000) cache.delete(cache.keys().next().value!); cache.set(k, { t: Date.now(), v }); }

// 도배 방지: IP 하나가 1분에 30번, 인스턴스가 하루 DAILY번
const hits = new Map<string, number[]>();
let day = "", used = 0;
function limited(ip: string): boolean {
  const now = Date.now(), L = (hits.get(ip) ?? []).filter((t) => now - t < 60e3);
  L.push(now); hits.set(ip, L);
  if (hits.size > 5000) hits.clear();
  return L.length > 30;
}
function spend(): boolean {
  const d = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);   // 한국 날짜
  if (d !== day) { day = d; used = 0; }
  if (used >= DAILY) return false;
  used++; return true;
}

async function api(path: string, params: Record<string, string>) {
  const qs = new URLSearchParams({ authKey: KEY, format: "json", ...params });
  let last: unknown;
  for (const base of ["https://data4library.kr/api/", "http://data4library.kr/api/"]) {
    try {
      const r = await fetch(base + path + "?" + qs, { signal: AbortSignal.timeout(10000) });
      if (!r.ok) { last = "HTTP " + r.status; continue; }
      const j = await r.json();
      if (j?.response?.error) throw new Error("api:" + j.response.error);
      return j.response;
    } catch (e) {
      if (String(e).includes("api:")) throw e;
      last = e;
    }
  }
  throw new Error("upstream " + String(last));
}

const isbnOk = (s: string | null) => /^\d{10}(\d{3})?$/.test(s ?? "") ? s! : null;
const str = (v: unknown) => (typeof v === "string" ? v.trim() : v == null ? "" : String(v));

Deno.serve(async (req) => {
  const h = { ...cors(req), "Content-Type": "application/json; charset=utf-8" };
  const out = (v: unknown, status = 200, extra: Record<string, string> = {}) => new Response(JSON.stringify(v), { status, headers: { ...h, ...extra } });
  if (req.method === "OPTIONS") return new Response(null, { headers: h });
  if (!KEY) return out({ error: "no_key" }, 500);

  const u = new URL(req.url);
  const q = (u.searchParams.get("q") ?? "").trim().slice(0, 60);
  const page = Math.min(Math.max(parseInt(u.searchParams.get("p") ?? "1") || 1, 1), 20);
  const isbn = isbnOk(u.searchParams.get("isbn"));
  const lib = /^\d{1,10}$/.test(u.searchParams.get("lib") ?? "") ? u.searchParams.get("lib")! : null;

  let kind: "q" | "isbn" | "lib", key: string;
  if (isbn && lib) { kind = "lib"; key = `l:${lib}:${isbn}`; }
  else if (isbn) { kind = "isbn"; key = `i:${isbn}`; }
  else if (q.length >= 2) { kind = "q"; key = `q:${q.toLowerCase()}:${page}`; }
  else return out({ error: "bad_request" }, 400);

  const hit = getC(key, TTL[kind]);
  if (hit !== undefined) return out(hit, 200, { "Cache-Control": "max-age=600", "X-Cache": "hit" });

  const ip = req.headers.get("x-forwarded-for")?.split(",")[0].trim() ?? "?";
  if (limited(ip)) return out({ error: "slow_down" }, 429);
  if (!spend()) return out({ error: "quota" }, 429);

  try {
    let v: unknown;
    if (kind === "q") {
      const r = await api("srchBooks", { keyword: q, pageNo: String(page), pageSize: "20" });
      v = {
        n: +r.numFound || 0,
        docs: (r.docs ?? []).map((x: { doc: Record<string, unknown> }) => x.doc).filter((d: Record<string, unknown>) => isbnOk(str(d.isbn13)))
          .map((d: Record<string, unknown>) => ({ t: str(d.bookname), a: str(d.authors), p: str(d.publisher), y: str(d.publication_year), i: str(d.isbn13), img: /^https?:\/\//.test(str(d.bookImageURL)) ? str(d.bookImageURL).replace(/^http:/, "https:") : "" })),
      };
    } else if (kind === "isbn") {
      // 서울(region=11)만. 많이 가진 책은 여러 쪽이라 최대 3쪽(600곳)까지
      const libs: unknown[] = [];
      let n = 0;
      for (let pg = 1; pg <= 3; pg++) {
        if (pg > 1 && !spend()) break;
        const r = await api("libSrchByBook", { isbn, region: "11", pageNo: String(pg), pageSize: "200" });
        n = +r.numFound || 0;
        const L = (r.libs ?? []).map((x: { lib: Record<string, unknown> }) => x.lib);
        for (const l of L) libs.push({ c: str(l.libCode), n: str(l.libName), addr: str(l.address), tel: str(l.tel), ll: [+str(l.latitude) || 0, +str(l.longitude) || 0], web: str(l.homepage), hours: str(l.operatingTime), closed: str(l.closed) });
        if (libs.length >= n || L.length < 200) break;
      }
      v = { n, libs };
    } else {
      const r = await api("bookExist", { libCode: lib!, isbn13: isbn! });
      v = { has: r.result?.hasBook === "Y", loan: r.result?.loanAvailable === "Y" };
    }
    setC(key, v);
    return out(v, 200, { "Cache-Control": "max-age=600" });
  } catch (e) {
    const m = String(e);
    return out({ error: /api:/.test(m) ? "api" : "upstream", msg: m.slice(0, 200) }, 502);
  }
});
