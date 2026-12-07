// 블로그 후기 모아보기 — 카카오(다음) 블로그 검색 API 중계
// 카카오 REST 키는 브라우저에 노출하지 않도록 Supabase 비밀값(KAKAO_REST_KEY, car-route와 같은 키)으로만 쓴다.
// 배포: Supabase 대시보드 > Edge Functions > 새 함수 "blog"에 이 코드 붙여넣기, "Verify JWT" 끄기.
// 호출: GET /functions/v1/blog?name=학원이름&area=동이름
// 돌려주는 값: { total, items:[{ t:제목, s:요약, u:https 주소, b:블로그 이름, d:YYYY-MM-DD, ad:광고 문구 보임, own:학원 블로그 }] }
// 글 본문은 가져오지 않는다(검색 결과의 제목·요약만). 광고 표시는 요약에 보이는 문구로만 판단한다.

const KEY = Deno.env.get("KAKAO_REST_KEY") ?? "";
const ORIGINS = (Deno.env.get("ALLOWED_ORIGINS") ?? "*").split(",").map((s) => s.trim());
const DAILY = +(Deno.env.get("BLOG_DAILY") ?? "5000");   // 함수 인스턴스 하나가 하루에 보낼 최대 호출 수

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

// 같은 검색은 하루 동안 다시 쓴다(인스턴스 메모리)
const cache = new Map<string, { t: number; v: unknown }>();
const TTL = 24 * 3600e3;
function getC(k: string) { const c = cache.get(k); return c && Date.now() - c.t < TTL ? c.v : undefined; }
function setC(k: string, v: unknown) { if (cache.size > 5000) cache.delete(cache.keys().next().value!); cache.set(k, { t: Date.now(), v }); }

// 도배 방지: IP 하나가 1분에 60번(상세를 열면 자동으로 찾으므로 넉넉히), 인스턴스가 하루 DAILY번
const hits = new Map<string, number[]>();
let day = "", used = 0;
function limited(ip: string): boolean {
  const now = Date.now(), L = (hits.get(ip) ?? []).filter((t) => now - t < 60e3);
  L.push(now); hits.set(ip, L);
  if (hits.size > 5000) hits.clear();
  return L.length > 60;
}
function spend(): boolean {
  const d = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
  if (d !== day) { day = d; used = 0; }
  if (used >= DAILY) return false;
  used++; return true;
}

const ENT: Record<string, string> = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&#x27;": "'", "&nbsp;": " " };
const text = (s: string) => String(s ?? "").replace(/<[^>]*>/g, "").replace(/&[#\w]+;/g, (m) => ENT[m] ?? " ").replace(/\s+/g, " ").trim();
const norm = (s: string) => s.replace(/[\s()·.,\-_]/g, "").toLowerCase();
// 학원 이름에서 「학원」「교습소」 같은 꼬리를 뗀 핵심어(결과 걸러내기용)
const core = (n: string) => norm(n).replace(/(학원|교습소|어학원|전문학원|공부방)$/u, "") || norm(n);

// 광고·협찬 표시 문구(공정위 「추천·보증 심사지침」의 경제적 이해관계 표시 예시)
const AD = /소정의\s*(원고료|수수료)|원고료를?\s*(지원|제공)|(무상|무료)으?로?\s*(제공|지원)받|제공받(아|고|은)|지원받(아|고|은)|협찬|유료\s*광고|#광고|\[광고\]|체험단|서포터즈|업체로부터|대가를?\s*받/;

Deno.serve(async (req) => {
  const h = { ...cors(req), "Content-Type": "application/json; charset=utf-8" };
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: h });
  const u = new URL(req.url);
  const name = (u.searchParams.get("name") ?? "").trim().slice(0, 40);
  const area = (u.searchParams.get("area") ?? "").trim().slice(0, 20);
  if (name.length < 2) return new Response(JSON.stringify({ error: "name" }), { status: 400, headers: h });
  if (!KEY) return new Response(JSON.stringify({ error: "nokey" }), { status: 503, headers: h });
  const ip = req.headers.get("x-forwarded-for")?.split(",")[0].trim() ?? "";
  if (limited(ip)) return new Response(JSON.stringify({ error: "rate" }), { status: 429, headers: h });

  const q = `${name} ${area}`.trim(), ck = norm(q);
  const hit = getC(ck);
  if (hit) return new Response(JSON.stringify(hit), { headers: { ...h, "Cache-Control": "public, max-age=3600" } });
  if (!spend()) return new Response(JSON.stringify({ error: "daily" }), { status: 429, headers: h });

  try {
    const r = await fetch("https://dapi.kakao.com/v2/search/blog?" + new URLSearchParams({ query: q, sort: "accuracy", size: "30" }),
      { headers: { Authorization: "KakaoAK " + KEY }, signal: AbortSignal.timeout(10000) });
    if (!r.ok) return new Response(JSON.stringify({ error: "upstream", status: r.status }), { status: 502, headers: h });
    const j = await r.json();
    const key = core(name);
    type Item = { t: string; s: string; u: string; b: string; d: string; ad: boolean; own: boolean };
    const items: Item[] = [];
    for (const x of (j.documents ?? []) as Record<string, string>[]) {
      const t = text(x.title), s = text(x.contents), b = text(x.blogname);
      const url = String(x.url ?? "").replace(/^http:\/\//, "https://");
      if (!/^https:\/\/[^\s"<>]+$/.test(url) || !norm(t + s).includes(key)) continue;   // 학원 이름이 제목·요약에 있는 글만
      items.push({ t, s: s.length > 160 ? s.slice(0, 159) + "…" : s, u: url, b, d: String(x.datetime ?? "").slice(0, 10),
        ad: AD.test(t + " " + s), own: key.length >= 2 && norm(b).includes(key) });
      if (items.length >= 12) break;
    }
    const v = { total: items.length, items };
    setC(ck, v);
    return new Response(JSON.stringify(v), { headers: { ...h, "Cache-Control": "public, max-age=3600" } });
  } catch (e) {
    return new Response(JSON.stringify({ error: "fetch", detail: String(e).slice(0, 100) }), { status: 502, headers: h });
  }
});
