// 홈 화면 앱(PWA)용 서비스 워커.
// 같은 주소의 화면·아이콘만 다룬다. Supabase·카카오 등 다른 주소와 data/ 자료는 손대지 않아 늘 최신으로 받는다.
// 화면(HTML): 네트워크 우선, 끊기면 마지막으로 받은 화면 → 그것도 없으면 연결 안내.
const VER = 'v1';
const CACHE = 'ianmap-' + VER;
const ICONS = ['icons/icon-192.png', 'icons/icon-512.png', 'icons/maskable-512.png', 'icons/apple-touch-icon.png'];
const OFFLINE = `<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>아이안심맵</title><style>body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#f3f5f2;color:#1b2a23;font-family:system-ui,sans-serif;text-align:center;padding:24px}
button{margin-top:16px;border:0;border-radius:12px;background:#1b5444;color:#fff;font:inherit;font-weight:700;padding:12px 20px}</style></head>
<body><div><div style="font-size:40px">📍</div><h1 style="font-size:1.2rem">인터넷 연결을 확인해 주세요</h1>
<p style="color:#5a6a62;margin:0">아이안심맵은 지도와 학원 정보를 인터넷으로 불러옵니다.</p>
<button onclick="location.reload()">다시 시도</button></div></body></html>`;

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ICONS)).catch(() => {}).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith('ianmap-') && k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET') return;
  const u = new URL(r.url);
  if (u.origin !== location.origin) return;                 // Supabase·카카오·글꼴 등은 브라우저가 그대로 처리
  const scope = new URL(self.registration.scope).pathname;
  const path = u.pathname.slice(scope.length);
  if (path.startsWith('icons/')) {                           // 아이콘: 캐시 우선
    e.respondWith(caches.match(r).then(hit => hit || fetch(r)));
    return;
  }
  if (r.mode === 'navigate') {                               // 화면: 네트워크 우선
    e.respondWith(fetch(r).then(res => {
      if (res.ok && !path.startsWith('admin')) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(r, copy)); }
      return res;
    }).catch(() => caches.match(r, { ignoreSearch:true }).then(hit => hit || caches.match(scope))
      .then(hit => hit || new Response(OFFLINE, { headers: { 'Content-Type': 'text/html; charset=utf-8' } }))));
  }
  // 그 밖(data/*.json 등)은 손대지 않는다
});
