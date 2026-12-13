// 앱 화면과 본문을 저장해 두고 오프라인에서도 연다. 값은 build_app.py가 채운다.
// 파일마다 내용 해시를 붙여('파일?h=해시') 저장하므로, 업데이트할 때 내용이 바뀐 파일만 새로 받는다.
const CACHE = 'ob-files';
const FILES = {"conc/G0.json": "6bf67a608788", "conc/G1.json": "6a16c82a630a", "conc/G10.json": "3fac40f6ea7a", "conc/G11.json": "35fef4f56bbd", "conc/G2.json": "e674dec53e35", "conc/G3.json": "1f3a1b93bc35", "conc/G4.json": "b1f0b75ff018", "conc/G5.json": "9bcbc600a9d0", "conc/G6.json": "adf68b32e048", "conc/G7.json": "1e0210cf9d52", "conc/G8.json": "17c6cdab3721", "conc/G9.json": "426b98029f6a", "conc/H0.json": "3dbc5c853679", "conc/H1.json": "56fa3bdb0799", "conc/H10.json": "bc2cd9f4feaa", "conc/H11.json": "1a80916d86cd", "conc/H12.json": "2c80eb947112", "conc/H13.json": "bfccb15b2099", "conc/H14.json": "dc75d633c894", "conc/H15.json": "1f7c4a03ea4d", "conc/H16.json": "07daf207c6c7", "conc/H17.json": "b0ed57318282", "conc/H2.json": "d17973361390", "conc/H3.json": "2dc5d470e242", "conc/H4.json": "3258ddaedf8b", "conc/H5.json": "eb5d89901b0e", "conc/H6.json": "cf1e9037e35a", "conc/H7.json": "cb107b71a782", "conc/H8.json": "04716382ed1b", "conc/H9.json": "ed32754cee38", "conc/forms-G.json": "754e9db4d24f", "conc/forms-H.json": "2b7dc22ea34b", "conc/words.json": "e0cadb6bfe3d", "icons/icon-192.png": "6e0fde7555e6", "icons/icon-512.png": "535501458e46", "index.html": "fd6a45f80d18", "ko/1ch.json": "fbeb7dc8d623", "ko/1co.json": "90d4b7b1a238", "ko/1jn.json": "861914842885", "ko/1ki.json": "6dafc617a9fc", "ko/1pe.json": "73e3b4adcf7b", "ko/1sa.json": "014fbabe8d56", "ko/1th.json": "2ede447e3c13", "ko/1ti.json": "f5b909d7b21e", "ko/2ch.json": "a3b60b96baa0", "ko/2co.json": "94d0ded96875", "ko/2jn.json": "ba6538c69ac0", "ko/2ki.json": "2051140bceb5", "ko/2pe.json": "cba58726cb79", "ko/2sa.json": "6c2e1a9f33db", "ko/2th.json": "0ba55c3eede5", "ko/2ti.json": "e46d4967ab00", "ko/3jn.json": "daa25b291b80", "ko/act.json": "946c11ce64f8", "ko/amo.json": "61d6938c54fc", "ko/col.json": "5ea0d799ce79", "ko/dan.json": "219f3ec08a26", "ko/deu.json": "a9a12350c82c", "ko/ecc.json": "9588a6d5f45c", "ko/eph.json": "7979864da999", "ko/est.json": "6b6411547c6b", "ko/exo.json": "32b580bbbcb4", "ko/ezk.json": "c25f301fc74c", "ko/ezr.json": "42ae37b94af6", "ko/gal.json": "3042532778a7", "ko/gen.json": "990567dada6f", "ko/hab.json": "d9a7a01757e0", "ko/hag.json": "0ec6e90c098b", "ko/heb.json": "556cb55dca8d", "ko/hos.json": "abb064a61e9f", "ko/isa.json": "86a34b2f5c3b", "ko/jas.json": "85004493f815", "ko/jdg.json": "ae55001b8e70", "ko/jer.json": "3863b8bb89de", "ko/jhn.json": "6bb34a9c53e9", "ko/job.json": "0221c94ce64d", "ko/jol.json": "ac21a4d27d90", "ko/jon.json": "c91aaee6261b", "ko/jos.json": "ff755db06d8a", "ko/jud.json": "fa0b40e782b6", "ko/lam.json": "ab41eb3c6ebe", "ko/lev.json": "ce3212fd5eea", "ko/luk.json": "505fefedb65f", "ko/mal.json": "ba3ae13f1cfd", "ko/mat.json": "3a73994b248c", "ko/mic.json": "e547568780e4", "ko/mrk.json": "16424713f76b", "ko/nam.json": "8321bfc7b6d4", "ko/neh.json": "b131faa2a8e8", "ko/num.json": "c4fb64a68f80", "ko/oba.json": "7fd33716d2f7", "ko/phm.json": "d24692686af5", "ko/php.json": "590d528611a8", "ko/pro.json": "20b29f3188c2", "ko/psa.json": "77128e01df37", "ko/rev.json": "d9a606f32785", "ko/rom.json": "d02563dde15b", "ko/rut.json": "503ee8387341", "ko/sng.json": "b43959922883", "ko/tit.json": "408f082e4d03", "ko/zec.json": "be2df0641737", "ko/zep.json": "459c235c8992", "manifest.webmanifest": "19f67c378177", "parts/1ch-01-09.json": "b22b255d8a04", "parts/1ch-10-29.json": "e38a93b1c142", "parts/1co-01-16.json": "35877cf4e026", "parts/1jn-01-05.json": "a28a10241730", "parts/1ki-01-11.json": "8cd02c076ef9", "parts/1ki-12-22.json": "a1be1c6bb38b", "parts/1pe-01-05.json": "8b39266b9901", "parts/1sa-01-15.json": "36210d3e9802", "parts/1sa-16-31.json": "049f6d5cf5a1", "parts/1th-01-05.json": "8e76510187dd", "parts/1ti-01-06.json": "9eeb8754630d", "parts/2ch-01-09.json": "f8eede99d8d6", "parts/2ch-10-36.json": "1b09e7de1587", "parts/2co-01-13.json": "5154a388170e", "parts/2jn-01.json": "a518555a125d", "parts/2ki-01-13.json": "29c1fa970c77", "parts/2ki-14-25.json": "eb72b02d8681", "parts/2pe-01-03.json": "f1d0c6ac2a8e", "parts/2sa-01-12.json": "7fd1ac8de43b", "parts/2sa-13-24.json": "3d42237487b4", "parts/2th-01-03.json": "1c902de0a899", "parts/2ti-01-04.json": "2b2234eb0b54", "parts/3jn-01.json": "ce48ece462f6", "parts/act-01-14.json": "c57c0113c331", "parts/act-15-28.json": "35bcf5a1380b", "parts/amo-01-09.json": "1d9b00241b5b", "parts/col-01-04.json": "dbff397f8826", "parts/dan-01-12.json": "6027c91339af", "parts/deu-01-11.json": "cff7b9c50a31", "parts/deu-12-34.json": "0301f967cc32", "parts/ecc-01-12.json": "8cf5743d68b0", "parts/eph-01-06.json": "87d913d1f32f", "parts/est-01-10.json": "ac40ddb0b3af", "parts/exo-01-18.json": "f60f45f07480", "parts/exo-19-40.json": "6c400398665e", "parts/ezk-01-24.json": "26eb3df76a0e", "parts/ezk-25-48.json": "4df36bd76512", "parts/ezr-01-10.json": "97b833c06c1c", "parts/gal-01-06.json": "2e9d5fa820a7", "parts/gen-01-11.json": "ef64a89097eb", "parts/gen-12-25.json": "47f0047c3dd7", "parts/gen-26-50.json": "9326c3614fea", "parts/hab-01-03.json": "e5cd84671494", "parts/hag-01-02.json": "1f263c801103", "parts/heb-01-13.json": "386bb962eb09", "parts/hos-01-14.json": "77fe9c1f2842", "parts/isa-01-39.json": "73735c716411", "parts/isa-40-66.json": "439182fb48a9", "parts/jas-01-05.json": "d84aad6b77e8", "parts/jdg-01-21.json": "db36ffc0b6cb", "parts/jer-01-25.json": "b704eb8cadcb", "parts/jer-26-52.json": "3868b5b415a0", "parts/jhn-01-12.json": "a4ddf1a98dc0", "parts/jhn-13-21.json": "bb0dd29f2f05", "parts/job-01-21.json": "8e4a561b6151", "parts/job-22-42.json": "f699c2c87545", "parts/jol-01-03.json": "6a954bfd73a1", "parts/jon-01-04.json": "7898eef7f6f1", "parts/jos-01-24.json": "de5586788f1e", "parts/jud-01.json": "ca0c7291fac5", "parts/lam-01-05.json": "0a0d4166fbd1", "parts/lev-01-27.json": "9c9d56ae26dc", "parts/luk-01-12.json": "9440d2744673", "parts/luk-13-24.json": "845def331aa4", "parts/mal-01-04.json": "928744a18031", "parts/mat-01-14.json": "92cec6e06f91", "parts/mat-15-28.json": "1c46677ca19d", "parts/mic-01-07.json": "f48b1a506024", "parts/mrk-01-16.json": "8a81c5a4fde3", "parts/nam-01-03.json": "00cc1726da8c", "parts/neh-01-13.json": "647a45ba514d", "parts/num-01-19.json": "65ad9983ebfd", "parts/num-20-36.json": "94785ba4bb2c", "parts/oba-01.json": "1cca5f8a699e", "parts/phm-01.json": "e12dabc20748", "parts/php-01-04.json": "331d4a77d8d1", "parts/pro-01-31.json": "c5df478f11e3", "parts/psa-001-041.json": "e339e62fd5a4", "parts/psa-042-072.json": "c7d0bc3b16fd", "parts/psa-073-089.json": "94f1a991ecc5", "parts/psa-090-106.json": "1a92c74b7238", "parts/psa-107-150.json": "70ac30a8640e", "parts/rev-01-22.json": "d31d5a54c1d5", "parts/rom-01-16.json": "29ff5b1f19e1", "parts/rut-01-04.json": "50ec9ffc184a", "parts/sng-01-08.json": "bee0e43b1d95", "parts/tit-01-03.json": "02481ed2a160", "parts/zec-01-14.json": "662fb092bcfd", "parts/zep-01-03.json": "a25c192188da"};   // { 파일: 내용의 SHA-1 앞 12자리 }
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
