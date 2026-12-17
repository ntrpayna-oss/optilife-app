#!/usr/bin/env python3
"""สร้าง OptiLife เวอร์ชันเว็บ (PWA สำหรับ GitHub Pages) จาก www/ ของแอป Android

- อ่าน www/ เป็นต้นฉบับเดียว ไม่แก้ไฟล์ใน www/ (APK เดิมจึงไม่ถูกกระทบ)
- เขียนผลลัพธ์ไปที่ _site/ (หรือโฟลเดอร์ที่ส่งเป็นอาร์กิวเมนต์)
- ทุกจุดที่แก้ต้องเจอข้อความต้นฉบับครบ 1 ครั้ง ไม่เช่นนั้นจะหยุด เพื่อไม่ให้ได้เว็บที่พังแบบเงียบ ๆ

ใช้: python3 scripts/build_web.py [OUT_DIR]
"""
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WWW = ROOT / 'www'
WEB = ROOT / 'web'
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / '_site'


def sub1(text, old, new, what):
    n = text.count(old)
    if n != 1:
        sys.exit(f'[build_web] ERROR: "{what}" พบ {n} ครั้ง (ต้องพบ 1 ครั้ง) — www/index.html อาจเปลี่ยนไป ให้ปรับ scripts/build_web.py')
    return text.replace(old, new)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    html = (WWW / 'index.html').read_text(encoding='utf-8')

    # 1) GitHub Pages เปิดที่ /<repo>/ ไม่ใช่ราก โดเมน: เปลี่ยนลิงก์ /assets/... เป็นแบบสัมพัทธ์
    html = re.sub(r'(src|href)="/assets/', r'\1="assets/', html)
    # 2) manifest + ไอคอนของเวอร์ชันเว็บ (manifest เดิมชี้ไปไอคอนที่ไม่มีอยู่จริง)
    html = re.sub(r'<link rel="manifest" href="[^"]*">', '<link rel="manifest" href="manifest.webmanifest">', html, count=1)
    html = re.sub(r'<link rel="icon" href="[^"]*">', '<link rel="icon" type="image/png" href="icon-192.png">', html, count=1)
    html = re.sub(r'<link rel="apple-touch-icon" href="[^"]*">', '<link rel="apple-touch-icon" href="apple-touch-icon.png">', html, count=1)
    if 'href="manifest.webmanifest"' not in html or 'href="icon-192.png"' not in html:
        sys.exit('[build_web] ERROR: แก้ลิงก์ manifest/icon ไม่สำเร็จ')
    if '"/assets/' in html:
        sys.exit('[build_web] ERROR: ยังมีลิงก์ /assets/ แบบสัมบูรณ์เหลืออยู่')

    # 3) แจ้งเตือนบนเว็บ: รอ service worker ให้พร้อมก่อนเรียก showNotification
    #    (Android Chrome ไม่รองรับ new Notification() ต้องผ่าน service worker เท่านั้น)
    html = sub1(html,
                'const r=await navigator.serviceWorker.getRegistration();if(r){await r.showNotification(',
                'const r=await (window.olSWReady?window.olSWReady():navigator.serviceWorker.getRegistration());if(r){await r.showNotification(',
                'ntShow service worker registration')
    # 4) ทุกครั้งที่บันทึกข้อมูล ส่งรายการแจ้งเตือนล่วงหน้าให้ service worker ด้วย
    html = sub1(html, 'function ntSync(){clearTimeout(ntSync.t);',
                'function ntSync(){try{window.olWebSync&&window.olWebSync()}catch(e){}clearTimeout(ntSync.t);',
                'ntSync hook')
    # 5) ข้อความอธิบายในหน้าการแจ้งเตือน (ฝั่งเว็บ) ให้ตรงกับความสามารถจริงของเบราว์เซอร์
    html = sub1(html, "'การแจ้งเตือนเว็บทำงานได้เมื่อแอป/หน้าเว็บยังทำงานอยู่'",
                "'เวอร์ชันเว็บแจ้งเตือนผ่านระบบของเบราว์เซอร์ได้ขณะเปิดแอปหรือแอปยังทำงานอยู่เบื้องหลัง ถ้าเพิ่มแอปลงหน้าจอหลัก Chrome อาจตรวจการแจ้งเตือนให้เป็นระยะแม้ปิดแอป แต่ไม่รับประกันว่าตรงนาที ต้องการแจ้งเตือนตรงเวลาแม้ปิดแอปให้ใช้ APK'",
                'web notification note')
    #    คำแนะนำ "นาฬิกาปลุกและการเตือนความจำ" ใช้กับ APK เท่านั้น — แสดงเฉพาะตอนเป็น native
    html = sub1(html, ' · หากใช้ Android 12 ขึ้นไป อาจต้องอนุญาต “นาฬิกาปลุกและการเตือนความจำ” เพื่อให้ตรงเวลา',
                "${nat?' · หากใช้ Android 12 ขึ้นไป อาจต้องอนุญาต “นาฬิกาปลุกและการเตือนความจำ” เพื่อให้ตรงเวลา':''}",
                'android 12 note')
    # 6) โหลด web runtime หลังสคริปต์หลักของแอป
    html = sub1(html, '</body>', '<script src="web-runtime.js"></script>\n</body>', '</body>')

    (OUT / 'index.html').write_text(html, encoding='utf-8')

    # assets ของแอป (ปลั๊กอิน Capacitor ฝั่งเว็บ) — แก้ตัวโหลด modulepreload ของ Vite ให้เป็นแบบสัมพัทธ์
    shutil.copytree(WWW / 'assets', OUT / 'assets')
    patched = 0
    for js in (OUT / 'assets').glob('*.js'):
        t = js.read_text(encoding='utf-8')
        if 'return"/"+' in t:
            t = re.sub(r'return"/"\+(\w+)', r'return \1', t)
            js.write_text(t, encoding='utf-8')
            patched += 1
    if patched != 1:
        sys.exit(f'[build_web] ERROR: แก้ตัวโหลด Vite ได้ {patched} ไฟล์ (ต้องเป็น 1)')

    for f in WEB.iterdir():
        if f.name != 'sw.js':
            shutil.copy2(f, OUT / f.name)
    (OUT / '.nojekyll').write_text('')

    files = sorted(p.relative_to(OUT).as_posix() for p in OUT.rglob('*') if p.is_file() and p.name != '.nojekyll')
    h = hashlib.sha256()
    for rel in files:
        h.update(rel.encode())
        h.update((OUT / rel).read_bytes())
    build = h.hexdigest()[:12]
    precache = ['./'] + [f for f in files if f not in ('manifest.json',)]
    sw = (WEB / 'sw.js').read_text(encoding='utf-8')
    sw = sub1(sw, "'__BUILD__'", json.dumps(build), 'sw build id')
    sw = sub1(sw, '__PRECACHE__', json.dumps(precache, ensure_ascii=False), 'sw precache')
    (OUT / 'sw.js').write_text(sw, encoding='utf-8')

    print(f'[build_web] OK build={build} files={len(files) + 1} -> {OUT}')


if __name__ == '__main__':
    main()
