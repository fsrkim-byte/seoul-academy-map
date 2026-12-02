// 자동차 길찾기(실시간 교통 반영) — 카카오모빌리티 길찾기 API 중계
// 카카오 REST 키는 브라우저에 노출하면 안 되므로 Supabase 비밀값(KAKAO_REST_KEY)으로만 보관한다.
// 배포: Supabase 대시보드 > Edge Functions > 새 함수 "car-route"에 이 코드 붙여넣기,
//       "Verify JWT" 끄기, Settings > Edge Functions > Secrets에 KAKAO_REST_KEY 추가.
// 호출: GET /functions/v1/car-route?o=경도,위도&d=경도,위도

const KEY = Deno.env.get("KAKAO_REST_KEY") ?? "";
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

// 수도권 범위만 받는다(키 남용 방지)
function point(s: string | null): string | null {
  const m = /^(\d{3}\.\d{1,7}),(\d{2}\.\d{1,7})$/.exec(s ?? "");
  if (!m) return null;
  const x = +m[1], y = +m[2];
  return x > 126.3 && x < 127.9 && y > 36.9 && y < 38.3 ? `${x},${y}` : null;
}

Deno.serve(async (req) => {
  const h = { ...cors(req), "Content-Type": "application/json; charset=utf-8" };
  if (req.method === "OPTIONS") return new Response(null, { headers: h });
  const u = new URL(req.url), o = point(u.searchParams.get("o")), d = point(u.searchParams.get("d"));
  if (!o || !d) return new Response(JSON.stringify({ error: "bad_point" }), { status: 400, headers: h });
  if (!KEY) return new Response(JSON.stringify({ error: "no_key" }), { status: 500, headers: h });

  // 카카오 쪽 오류·시간 초과도 CORS 헤더를 붙인 JSON으로 돌려준다
  let j;
  try {
    const r = await fetch(`https://apis-navi.kakaomobility.com/v1/directions?origin=${o}&destination=${d}&priority=RECOMMEND&car_fuel=GASOLINE`, {
      headers: { Authorization: `KakaoAK ${KEY}` },
      signal: AbortSignal.timeout(10000),
    });
    if (!r.ok) return new Response(JSON.stringify({ error: "upstream", status: r.status }), { status: 502, headers: h });
    j = await r.json();
  } catch (e) {
    return new Response(JSON.stringify({ error: "upstream", msg: String(e) }), { status: 502, headers: h });
  }
  const rt = j.routes?.[0];
  if (!rt || rt.result_code !== 0) return new Response(JSON.stringify({ error: "no_route", code: rt?.result_code, msg: rt?.result_msg }), { status: 200, headers: h });

  // 브라우저에 필요한 것만: 요약, 도로별 혼잡도와 좌표, 안내 문구
  const roads: { s: number; v: number[] }[] = [], guides: { g: string; n: string; d: number }[] = [];
  for (const sec of rt.sections ?? []) {
    for (const rd of sec.roads ?? []) roads.push({ s: rd.traffic_state ?? 0, v: rd.vertexes.map((n: number) => Math.round(n * 1e6) / 1e6) });
    for (const g of sec.guides ?? []) guides.push({ g: g.guidance ?? "", n: g.name ?? "", d: g.distance ?? 0 });
  }
  const s = rt.summary;
  return new Response(JSON.stringify({ distance: s.distance, duration: s.duration, toll: s.fare?.toll ?? 0, taxi: s.fare?.taxi ?? 0, roads, guides }), {
    headers: { ...h, "Cache-Control": "max-age=60" },
  });
});
