/* OptiLife web service worker
   - ทำให้เปิดแอปได้แบบออฟไลน์ (PWA)
   - แสดงการแจ้งเตือนผ่านระบบ (Android Chrome ต้องใช้ showNotification ของ service worker)
   - เก็บรายการแจ้งเตือนล่วงหน้าที่หน้าเว็บส่งมา แล้วตรวจซ้ำเมื่อเบราว์เซอร์ปลุก service worker
     (periodic background sync / เปิดแอป / แตะการแจ้งเตือน)
   BUILD และ PRECACHE ถูกเติมโดย scripts/build_web.py */
const BUILD = "0d98ebe4ec46";
const PRECACHE = ["./", "apple-touch-icon.png", "assets/apple-touch-icon-BuCzdurN.png", "assets/esm-BHnN1RbH.js", "assets/esm-DHz3KYY3.js", "assets/icon-192-BXObtE81.png", "assets/index-DZvgRR5O.js", "assets/index-a34zLPwc.js", "assets/manifest-CVQpi6L2.json", "assets/web--ffdz2Su.js", "assets/web-BGTs-Seq.js", "icon-192.png", "icon-512.png", "icon-maskable-192.png", "icon-maskable-512.png", "index.html", "manifest.webmanifest", "web-runtime.js"];
const CACHE = 'optilife-web-' + BUILD;
const FONT_CACHE = 'optilife-fonts-v1';
const GRACE = 15 * 60 * 1000; // ตรงกับ NT_GRACE ในแอป

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(k => k.startsWith('optilife-web-') && k !== CACHE).map(k => caches.delete(k)));
    await self.clients.claim();
    await checkDue();
  })());
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    e.respondWith(caches.open(FONT_CACHE).then(async c => {
      const hit = await c.match(req);
      const net = fetch(req).then(r => { if (r && (r.ok || r.type === 'opaque')) c.put(req, r.clone()); return r; }).catch(() => hit);
      return hit || net;
    }));
    return;
  }
  if (url.origin !== location.origin) return;
  if (req.mode === 'navigate') {
    // network-first: ได้เวอร์ชันใหม่เมื่อออนไลน์ ใช้แคชเมื่อออฟไลน์
    e.respondWith(fetch(req, { cache: 'no-cache' }).then(r => {
      if (r && r.ok) { const cp = r.clone(); caches.open(CACHE).then(c => c.put('./index.html', cp)); }
      return r;
    }).catch(async () => (await caches.match(req, { ignoreSearch: true })) || caches.match('./index.html')));
    return;
  }
  // ไฟล์ของแอปเอง: ดึงตัวล่าสุดจากเน็ตก่อน (ตรวจกับเซิร์ฟเวอร์ทุกครั้ง) ถ้าออฟไลน์ค่อยใช้แคช
  // เพื่อให้อัปเดตใหม่บน GitHub Pages แสดงผลทันที ไม่ค้างเวอร์ชันเก่า
  e.respondWith(fetch(req, { cache: 'no-cache' }).then(r => {
    if (r && r.ok) { const cp = r.clone(); caches.open(CACHE).then(c => c.put(req, cp)); }
    return r;
  }).catch(async () => (await caches.match(req, { ignoreSearch: true })) || Response.error()));
});

/* ---------- ที่เก็บรายการแจ้งเตือนของ service worker ---------- */
function idb() {
  return new Promise((res, rej) => {
    const q = indexedDB.open('optilife-sw', 1);
    q.onupgradeneeded = () => q.result.createObjectStore('kv');
    q.onsuccess = () => res(q.result);
    q.onerror = () => rej(q.error);
  });
}
async function kvGet(k) {
  const db = await idb();
  return new Promise((res, rej) => { const r = db.transaction('kv').objectStore('kv').get(k); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
}
async function kvSet(k, v) {
  const db = await idb();
  return new Promise((res, rej) => { const t = db.transaction('kv', 'readwrite'); t.objectStore('kv').put(v, k); t.oncomplete = () => res(); t.onerror = () => rej(t.error); });
}

async function show(title, body, tag) {
  return self.registration.showNotification(title, {
    body, tag, lang: 'th', renotify: true,
    icon: 'icon-192.png', badge: 'icon-192.png',
    data: { url: self.registration.scope }
  });
}

/* แจ้งรายการที่ถึงเวลาแล้ว (ภายใน 15 นาที) เฉพาะตอนที่ไม่มีหน้าแอปเปิดอยู่บนจอ
   ถ้าหน้าแอปเปิดอยู่ แอปจะแจ้งเองทุก 20 วินาที จึงไม่ซ้ำกัน */
async function checkDue() {
  try {
    const sched = await kvGet('sched');
    if (!sched || !sched.on || !Array.isArray(sched.list)) return 0;
    if (self.Notification && Notification.permission !== 'granted') return 0;
    const wins = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    if (wins.some(w => w.visibilityState === 'visible')) return 0;
    const now = Date.now();
    const fired = (await kvGet('fired')) || {};
    let n = 0;
    for (const x of sched.list) {
      if (x.ft <= now && now - x.ft < GRACE && !fired[x.k] && !(sched.sent || {})[x.k]) {
        await show(x.ti, x.b, x.k);
        fired[x.k] = now; n++;
      }
    }
    for (const k in fired) if (now - fired[k] > 3 * 864e5) delete fired[k];
    await kvSet('fired', fired);
    return n;
  } catch (err) { console.error('[OptiLife SW] checkDue', err); return 0; }
}

self.addEventListener('message', e => {
  const d = e.data || {};
  if (d.type === 'ol-schedule') {
    e.waitUntil(kvSet('sched', { on: !!d.on, list: d.list || [], sent: d.sent || {}, at: Date.now() }));
  } else if (d.type === 'ol-fired') {
    e.waitUntil(kvGet('fired').then(f => { if (e.ports[0]) e.ports[0].postMessage(f || {}); }));
  } else if (d.type === 'ol-check') {
    e.waitUntil(checkDue().then(n => { if (e.ports[0]) e.ports[0].postMessage(n); }));
  }
});

self.addEventListener('periodicsync', e => { if (e.tag === 'ol-reminders') e.waitUntil(checkDue()); });
self.addEventListener('sync', e => { if (e.tag === 'ol-reminders') e.waitUntil(checkDue()); });

self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || self.registration.scope;
  e.waitUntil((async () => {
    const wins = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const w of wins) { if (w.url.startsWith(self.registration.scope) && 'focus' in w) return w.focus(); }
    return self.clients.openWindow(url);
  })());
});
