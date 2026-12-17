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

  mergeFired();
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) window.olWebSync(); else mergeFired();
  });
  window.addEventListener('pagehide', function () { window.olWebSync(); });
})();
