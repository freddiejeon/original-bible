// 앱 화면과 본문을 저장해 두고 오프라인에서도 연다. 값은 build_app.py가 채운다.
const CACHE = 'ob-3dcdd89a94';
const FILES = ["./", "conc/G0.json", "conc/G1.json", "conc/G10.json", "conc/G11.json", "conc/G2.json", "conc/G3.json", "conc/G4.json", "conc/G5.json", "conc/G6.json", "conc/G7.json", "conc/G8.json", "conc/G9.json", "conc/H0.json", "conc/H1.json", "conc/H10.json", "conc/H11.json", "conc/H12.json", "conc/H13.json", "conc/H14.json", "conc/H15.json", "conc/H16.json", "conc/H17.json", "conc/H2.json", "conc/H3.json", "conc/H4.json", "conc/H5.json", "conc/H6.json", "conc/H7.json", "conc/H8.json", "conc/H9.json", "conc/forms-G.json", "conc/forms-H.json", "conc/words.json", "icons/icon-192.png", "icons/icon-512.png", "index.html", "ko/1ch.json", "ko/1co.json", "ko/1jn.json", "ko/1ki.json", "ko/1pe.json", "ko/1sa.json", "ko/1th.json", "ko/1ti.json", "ko/2ch.json", "ko/2co.json", "ko/2jn.json", "ko/2ki.json", "ko/2pe.json", "ko/2sa.json", "ko/2th.json", "ko/2ti.json", "ko/3jn.json", "ko/act.json", "ko/amo.json", "ko/col.json", "ko/dan.json", "ko/deu.json", "ko/ecc.json", "ko/eph.json", "ko/est.json", "ko/exo.json", "ko/ezk.json", "ko/ezr.json", "ko/gal.json", "ko/gen.json", "ko/hab.json", "ko/hag.json", "ko/heb.json", "ko/hos.json", "ko/isa.json", "ko/jas.json", "ko/jdg.json", "ko/jer.json", "ko/jhn.json", "ko/job.json", "ko/jol.json", "ko/jon.json", "ko/jos.json", "ko/jud.json", "ko/lam.json", "ko/lev.json", "ko/luk.json", "ko/mal.json", "ko/mat.json", "ko/mic.json", "ko/mrk.json", "ko/nam.json", "ko/neh.json", "ko/num.json", "ko/oba.json", "ko/phm.json", "ko/php.json", "ko/pro.json", "ko/psa.json", "ko/rev.json", "ko/rom.json", "ko/rut.json", "ko/sng.json", "ko/tit.json", "ko/zec.json", "ko/zep.json", "manifest.webmanifest", "parts/1ch-01-09.json", "parts/1ch-10-29.json", "parts/1co-01-16.json", "parts/1jn-01-05.json", "parts/1ki-01-11.json", "parts/1ki-12-22.json", "parts/1pe-01-05.json", "parts/1sa-01-15.json", "parts/1sa-16-31.json", "parts/1th-01-05.json", "parts/1ti-01-06.json", "parts/2ch-01-09.json", "parts/2ch-10-36.json", "parts/2co-01-13.json", "parts/2jn-01.json", "parts/2ki-01-13.json", "parts/2ki-14-25.json", "parts/2pe-01-03.json", "parts/2sa-01-12.json", "parts/2sa-13-24.json", "parts/2th-01-03.json", "parts/2ti-01-04.json", "parts/3jn-01.json", "parts/act-01-14.json", "parts/act-15-28.json", "parts/amo-01-09.json", "parts/col-01-04.json", "parts/dan-01-12.json", "parts/deu-01-11.json", "parts/deu-12-34.json", "parts/ecc-01-12.json", "parts/eph-01-06.json", "parts/est-01-10.json", "parts/exo-01-18.json", "parts/exo-19-40.json", "parts/ezk-01-24.json", "parts/ezk-25-48.json", "parts/ezr-01-10.json", "parts/gal-01-06.json", "parts/gen-01-11.json", "parts/gen-12-25.json", "parts/gen-26-50.json", "parts/hab-01-03.json", "parts/hag-01-02.json", "parts/heb-01-13.json", "parts/hos-01-14.json", "parts/isa-01-39.json", "parts/isa-40-66.json", "parts/jas-01-05.json", "parts/jdg-01-21.json", "parts/jer-01-25.json", "parts/jer-26-52.json", "parts/jhn-01-12.json", "parts/jhn-13-21.json", "parts/job-01-21.json", "parts/job-22-42.json", "parts/jol-01-03.json", "parts/jon-01-04.json", "parts/jos-01-24.json", "parts/jud-01.json", "parts/lam-01-05.json", "parts/lev-01-27.json", "parts/luk-01-12.json", "parts/luk-13-24.json", "parts/mal-01-04.json", "parts/mat-01-14.json", "parts/mat-15-28.json", "parts/mic-01-07.json", "parts/mrk-01-16.json", "parts/nam-01-03.json", "parts/neh-01-13.json", "parts/num-01-19.json", "parts/num-20-36.json", "parts/oba-01.json", "parts/phm-01.json", "parts/php-01-04.json", "parts/pro-01-31.json", "parts/psa-001-041.json", "parts/psa-042-072.json", "parts/psa-073-089.json", "parts/psa-090-106.json", "parts/psa-107-150.json", "parts/rev-01-22.json", "parts/rom-01-16.json", "parts/rut-01-04.json", "parts/sng-01-08.json", "parts/tit-01-03.json", "parts/zec-01-14.json", "parts/zep-01-03.json"];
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

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE && k !== AUDIO).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  if (new URL(e.request.url).pathname.includes('/audio/')) {
    e.respondWith(caches.open(AUDIO).then(c => c.match(e.request.url).then(hit => hit || fetch(e.request.url).then(r => {
      if (r.ok) c.put(e.request.url, r.clone());
      return r;
    }))).then(r => ranged(e.request, r)));
    return;
  }
  e.respondWith(caches.match(e.request, { ignoreSearch: true }).then(hit => hit || fetch(e.request)));
});
