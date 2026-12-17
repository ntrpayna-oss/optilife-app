/* OptiLife web runtime — โหลดเฉพาะเวอร์ชันเว็บ (ไม่อยู่ใน APK)
   ใช้ฟังก์ชันเดิมของแอป (NT, ntDue, ntNative, S, DB) ไม่สร้างข้อมูลใหม่หรือข้อมูลจำลอง */
(function () {
  'use strict';
  var hasSW = 'serviceWorker' in navigator && location.protocol !== 'file:';

  /* registration ที่พร้อมใช้ (รอได้สูงสุด 4 วินาที) — ใช้ใน ntShow แทน getRegistration()
     เพราะตอนเปิดแอปครั้งแรก service worker อาจยังติดตั้งไม่เสร็จ */
  window.olSWReady = function () {
    if (!hasSW) return Promise.resolve(undefined);
    return Promise.race([
      navigator.serviceWorker.ready,
      new Promise(function (r) { setTimeout(function () { navigator.serviceWorker.getRegistration().then(r, function () { r(undefined); }); }, 4000); })
    ]).catch(function () { return undefined; });
  };

  function post(msg) {
    return window.olSWReady().then(function (reg) {
      var w = reg && (reg.active || reg.waiting || reg.installing);
      if (w) w.postMessage(msg);
      return reg;
    });
  }

  function ask(msg) {
    return window.olSWReady().then(function (reg) {
      var w = reg && reg.active;
      if (!w) return null;
      return new Promise(function (res) {
        var ch = new MessageChannel(), done = false;
        ch.port1.onmessage = function (e) { done = true; res(e.data); };
        w.postMessage(msg, [ch.port2]);
        setTimeout(function () { if (!done) res(null); }, 3000);
      });
    });
  }

  /* ส่งรายการแจ้งเตือน 7 วันข้างหน้า (คำนวณจากข้อมูลจริงด้วย ntDue ของแอป) ไปเก็บใน service worker */
  var syncT = 0;
  window.olWebSync = function () {
    clearTimeout(syncT);
    syncT = setTimeout(function () {
      try {
        if (typeof ntNative === 'function' && ntNative()) return; // APK ใช้ระบบ native อยู่แล้ว
        if (!hasSW || typeof NT !== 'function' || typeof ntDue !== 'function') return;
        var n = NT(), now = Date.now();
        var on = !!n.on && 'Notification' in window && Notification.permission === 'granted';
        var list = on ? ntDue(now - 15 * 6e4, now + 7 * 864e5).slice(0, 300) : [];
        post({ type: 'ol-schedule', on: on, list: list, sent: (S.p && S.p.ntSent) || {} }).then(function (reg) {
          if (on && reg) registerPeriodic(reg);
        });
      } catch (e) { console.error('[OptiLife web] sync', e); }
    }, 400);
  };

  /* Periodic Background Sync: Chrome อนุญาตเฉพาะเมื่อ "ติดตั้งแอป" ลงหน้าจอหลักแล้ว
     ความถี่ขึ้นกับเบราว์เซอร์ จึงเป็นส่วนเสริม ไม่ใช่การรับประกันว่าจะตรงเวลา */
  var periodicTried = false;
  function registerPeriodic(reg) {
    if (periodicTried || !reg || !('periodicSync' in reg)) return;
    periodicTried = true;
    var go = function () { return reg.periodicSync.register('ol-reminders', { minInterval: 15 * 60 * 1000 }).catch(function () {}); };
    if (navigator.permissions && navigator.permissions.query) {
      navigator.permissions.query({ name: 'periodic-background-sync' }).then(function (p) { if (p.state === 'granted') go(); }, function () {});
    } else go();
  }

  /* รวมรายการที่ service worker แจ้งไปแล้วตอนแอปไม่ได้เปิด เข้า S.p.ntSent เพื่อไม่ให้แจ้งซ้ำ */
  function mergeFired() {
    if (!hasSW) return;
    ask({ type: 'ol-fired' }).then(function (f) {
      try {
        if (!f || typeof S === 'undefined' || !S.p) return;
        var sent = S.p.ntSent && typeof S.p.ntSent === 'object' ? S.p.ntSent : (S.p.ntSent = {});
        var ch = false;
        for (var k in f) if (!sent[k]) { sent[k] = f[k]; ch = true; }
        if (ch && typeof DB !== 'undefined') DB.set('state', S);
      } catch (e) { console.error('[OptiLife web] merge', e); }
    });
  }

  /* ปุ่มเต็มหน้าจอ (เฉพาะเว็บ) — ซ่อนแถบที่อยู่ของ Chrome ให้แอปเต็มจอ
     ซ่อนปุ่มเมื่อเบราว์เซอร์ไม่รองรับ Fullscreen API */
  var de = document.documentElement;
  var fsOK = !!(de.requestFullscreen || de.webkitRequestFullscreen) && (document.fullscreenEnabled !== false);
  var fsEl = function () { return document.fullscreenElement || document.webkitFullscreenElement; };
  var ICON_IN = '<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>';
  var ICON_OUT = '<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5"/></svg>';
  function fsPaint(b) {
    var on = !!fsEl();
    b.innerHTML = on ? ICON_OUT : ICON_IN;
    b.setAttribute('aria-pressed', on);
    b.setAttribute('aria-label', on ? 'ออกจากโหมดเต็มหน้าจอ' : 'เต็มหน้าจอ');
    b.title = on ? 'ออกจากเต็มหน้าจอ' : 'เต็มหน้าจอ';
  }
  function fsToggle() {
    try {
      if (fsEl()) { (document.exitFullscreen || document.webkitExitFullscreen).call(document); return; }
      var p = (de.requestFullscreen ? de.requestFullscreen({ navigationUI: 'hide' }) : de.webkitRequestFullscreen());
      if (p && p.catch) p.catch(function () { if (typeof toast === 'function') toast('เปิดเต็มหน้าจอไม่ได้ในเบราว์เซอร์นี้'); });
    } catch (e) { if (typeof toast === 'function') toast('เปิดเต็มหน้าจอไม่ได้ในเบราว์เซอร์นี้'); }
  }
  function fsMount() {
    if (!fsOK) return;
    var top = document.querySelector('.hm .h-top');
    if (!top || top.querySelector('#olfs')) return;
    var b = document.createElement('button');
    b.id = 'olfs'; b.className = 'gb gls'; b.type = 'button';
    b.addEventListener('click', fsToggle);
    fsPaint(b);
    var lt = top.querySelector('[data-a="lite"]');
    top.insertBefore(b, lt || null);
  }
  if (fsOK) {
    var st = document.createElement('style');
    st.textContent = '#olfs{flex:none;margin-left:auto}.h-top #olfs+.gls.lt{margin-left:0}#olfs[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}@media(max-width:400px){.hm .h-top{gap:6px}.hm .h-top h1{font-size:25px}.hm .h-top .gb{width:38px;height:38px}.hm .h-top .gb .i{width:19px;height:19px}.hm .h-top .lt{padding-left:11px;padding-right:11px}}';
    document.head.appendChild(st);
    var mo = new MutationObserver(fsMount);
    var watch = function () { var app = document.getElementById('app') || document.body; mo.observe(app, { childList: true, subtree: true }); fsMount(); };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watch); else watch();
    ['fullscreenchange', 'webkitfullscreenchange'].forEach(function (ev) {
      document.addEventListener(ev, function () { var b = document.getElementById('olfs'); if (b) fsPaint(b); });
    });
  }

  /* เมื่อมีเวอร์ชันใหม่ขึ้นบน GitHub Pages: service worker ตัวใหม่เข้าควบคุม → โหลดหน้าใหม่ 1 ครั้งให้ได้ไฟล์ใหม่ครบ */
  if (hasSW && navigator.serviceWorker.controller) {
    var reloaded = false;
    navigator.serviceWorker.addEventListener('controllerchange', function () {
      if (reloaded) return; reloaded = true;
      if (!document.querySelector('#ov .sh')) location.reload(); // ไม่รีโหลดระหว่างกำลังกรอกฟอร์ม
    });
  }

  mergeFired();
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) window.olWebSync(); else mergeFired();
  });
  window.addEventListener('pagehide', function () { window.olWebSync(); });
})();
