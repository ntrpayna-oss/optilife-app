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
