// 앱 화면과 본문을 저장해 두고 오프라인에서도 연다. 값은 build_app.py가 채운다.
// 파일마다 내용 해시를 붙여('파일?h=해시') 저장하므로, 업데이트할 때 내용이 바뀐 파일만 새로 받는다.
const CACHE = 'ob-files';
const FILES = __FILES__;   // { 파일: 내용의 SHA-1 앞 12자리 }
const key = f => `${f}?h=${FILES[f]}`;
const AUDIO = 'ob-audio-1';   // 음성은 들은 것부터 저장한다. 앱을 고쳐도 지우지 않는다

// 아이폰 사파리는 음성을 범위 요청으로 받으므로 206으로 잘라 준다
function ranged(req, r) {
  const m = /bytes=(\d+)-(\d*)/.exec(req.headers.get('range') || '');
  if (!m || !r.ok) return r;
  return r.arrayBuffer().then(b => {
    const s = +m[1], end = m[2] ? Math.min(+m[2], b.byteLength - 1) : b.byteLength - 1;
    return new Response(b.slice(s, end + 1), { status: 206, headers: {
      'Content-Type': 'audio/mpeg', 'Accept-Ranges': 'bytes', 'Content-Length': String(end - s + 1), 'Content-Range': `bytes ${s}-${end}/${b.byteLength}` } });
  });
}

async function same(r, f) {
  if (!r || !r.ok) return false;
  const d = new Uint8Array(await crypto.subtle.digest('SHA-1', await r.clone().arrayBuffer()));
  return [...d].map(b => b.toString(16).padStart(2, '0')).join('').startsWith(FILES[f]);
}
// 받은 내용이 해시와 다르면(배포 직후의 옛 파일) 저장하지 않고 설치를 멈춘다. 다음에 열 때 남은 파일부터 이어서 받는다
async function store(c, f) {
  if (await c.match(key(f))) return;
  let r = await caches.match(f, { ignoreSearch: true });   // 해시 없이 저장하던 옛 버전의 파일도 내용이 같으면 그대로 쓴다
  for (let n = 0; n < 3 && !await same(r, f); n++) r = await fetch(key(f), { cache: 'no-store' }).catch(() => null);   // 잠깐 끊긴 것은 다시 시도한다
  if (!await same(r, f)) throw new Error('받지 못함: ' + f);
  await c.put(key(f), r);
}
async function install() {
  const c = await caches.open(CACHE), left = Object.keys(FILES);
  await Promise.all(Array.from({ length: 6 }, async () => { while (left.length) await store(c, left.shift()); }));
  await self.skipWaiting();
}
async function activate() {
  for (const k of await caches.keys()) if (k !== CACHE && k !== AUDIO) await caches.delete(k);
  const c = await caches.open(CACHE), keep = new Set(Object.keys(FILES).map(f => new URL(key(f), location).href));
  for (const q of await c.keys()) if (!keep.has(q.url)) await c.delete(q);
  await self.clients.claim();
}

self.addEventListener('install', e => e.waitUntil(install()));
self.addEventListener('activate', e => e.waitUntil(activate()));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  if (new URL(e.request.url).pathname.includes('/audio/')) {
    e.respondWith(caches.open(AUDIO).then(c => c.match(e.request.url).then(hit => hit || fetch(e.request.url).then(r => {
      if (r.ok) c.put(e.request.url, r.clone());
      return r;
    }))).then(r => ranged(e.request, r)));
    return;
  }
  const f = e.request.url.split(/[?#]/)[0].slice(self.registration.scope.length) || 'index.html';
  if (!FILES[f]) return;
  e.respondWith(caches.open(CACHE).then(c => c.match(key(f))).then(hit => hit || fetch(e.request)));
});
