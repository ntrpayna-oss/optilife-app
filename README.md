# OptiLife (Android)

แอป OptiLife ที่สร้างเป็น APK ด้วย Capacitor 6 และแก้ระบบไมโครโฟนแล้ว

## วิธีโหลด APK
ไปที่แท็บ **Releases** ทางด้านขวาของหน้า repo แล้วเลือก build ล่าสุด จากนั้นแตะ **OptiLife.apk**

ทุกครั้งที่มีการแก้ไฟล์ใน `main` GitHub จะสร้าง APK ใหม่ให้อัตโนมัติ ใช้เวลาประมาณ 5 นาที ดูสถานะได้ที่แท็บ Actions

## โครงสร้าง
- `www/` คือตัวแอป (index.html) ถ้าจะแก้หน้าตาหรือฟีเจอร์ ให้แก้ที่นี่
- `app-res/` เก็บไอคอนและ splash เดิมของแอป
- `scripts/patch_android.py` เพิ่มสิทธิ์ RECORD_AUDIO และ `<queries>` RecognitionService ลงใน Manifest
- `keystore/debug.keystore` คือกุญแจเซ็นแอป ทำให้ APK ทุกเวอร์ชันจาก repo นี้ติดตั้งทับกันได้โดยข้อมูลไม่หาย **ห้ามลบไฟล์นี้**

## ระบบไมค์ (ปุ่มพูดเพิ่มงาน)
- APK เดิมเรียก Web Speech API ซึ่งใช้ใน Android WebView ไม่ได้ (จะได้ error `not-allowed` ทุกครั้ง) และไม่มีสิทธิ์ RECORD_AUDIO
- เวอร์ชันนี้เปลี่ยนไปใช้ปลั๊กอิน `@capacitor-community/speech-recognition` โดยเรียก `available()` → `checkPermissions()` → `requestPermissions()` → `start()` ตามลำดับ
- ข้อความแจ้งเตือนแยกกรณีกันแล้ว: ผู้ใช้ปฏิเสธสิทธิ์ / สิทธิ์ถูกปิดถาวร / ไมค์ไม่พร้อม / ไม่มีบริการรู้จำเสียง / ไม่มีเน็ต / ไม่ได้ยินเสียง

---

# OptiLife (Web / PWA) — branch `web-version`

เปิด OptiLife ผ่านลิงก์เว็บได้ทันทีโดยไม่ต้องติดตั้ง APK และกด “เพิ่มลงในหน้าจอหลัก” ใน Android Chrome เพื่อใช้แบบแอปได้

ลิงก์ (หลังเปิด GitHub Pages): **https://ntrpayna-oss.github.io/optilife-app/**

## หลักการ
- ตัวแอปมีต้นฉบับเดียวคือ `www/index.html` (ใช้ร่วมกับ APK) — เวอร์ชันเว็บ **ไม่แก้ไฟล์ใน `www/`**
- `scripts/build_web.py` สร้างเว็บไว้ใน `_site/` โดยปรับเฉพาะส่วนที่จำเป็นบนเว็บ แล้ว `.github/workflows/deploy-web.yml` นำไปไว้ที่ branch `gh-pages`
- ไฟล์เฉพาะเว็บอยู่ใน `web/`: `sw.js` (ออฟไลน์ + แจ้งเตือน), `manifest.webmanifest`, ไอคอน PWA, `web-runtime.js`
- workflow สร้าง APK (`build-apk.yml`) ไม่ถูกแก้ และยังทำงานเฉพาะ `main` เหมือนเดิม

## สิ่งที่ปรับให้เว็บ
- ลิงก์ `/assets/...` เปลี่ยนเป็นแบบสัมพัทธ์ เพื่อให้เปิดใต้ `/optilife-app/` ของ GitHub Pages ได้
- เพิ่ม service worker (เดิมแอปเรียก `sw.js` แต่ไม่มีไฟล์) ทำให้เปิดแบบออฟไลน์ได้ และติดตั้งเป็น PWA ได้
- manifest เดิมชี้ไปไอคอนที่ไม่มีอยู่จริง จึงสร้างไอคอน 192/512 และ maskable จากไอคอนแอปเดิม
- แจ้งเตือน: Android Chrome ใช้ `new Notification()` ไม่ได้ จึงแสดงผ่าน service worker และส่งรายการแจ้งเตือน 7 วันข้างหน้า (คำนวณจากข้อมูลจริงในแอป) ไปเก็บใน service worker ให้ตรวจซ้ำผ่าน Periodic Background Sync เมื่อแอปถูกติดตั้งลงหน้าจอหลัก

## ข้อจำกัดของเว็บ (ต่างจาก APK)
- แจ้งเตือนตรงเวลาเมื่อเปิดแอปอยู่หรือแอปยังทำงานเบื้องหลัง ถ้าปิดแอป Chrome จะปลุกให้ตรวจเป็นระยะเฉพาะเมื่อติดตั้งลงหน้าจอหลัก และความถี่ขึ้นกับ Chrome (ไม่รับประกันว่าตรงนาที) — APK ยังเป็นทางเลือกที่แจ้งเตือนตรงเวลาที่สุด
- ข้อมูลเก็บใน IndexedDB ของเบราว์เซอร์ในเครื่องนั้น (ไม่ซิงก์กับ APK หรือเครื่องอื่น)
- ไมค์ใช้ Web Speech ของ Chrome (ต้องมีอินเทอร์เน็ต)

## Build เอง
```
python3 scripts/build_web.py      # ได้โฟลเดอร์ _site/
cd _site && python3 -m http.server 8000
```
