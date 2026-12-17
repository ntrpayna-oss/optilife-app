#!/usr/bin/env python3
"""Run after `npx cap add android`, before `npx cap sync android`.

1. AndroidManifest.xml: add RECORD_AUDIO, optional microphone feature, and the
   Android 11+ <queries> entry for android.speech.RecognitionService.
2. Copy the original OptiLife icons and splash screens (app-res/) into android/.
3. Point the adaptive launcher icon at the original background/foreground PNGs.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAIN = ROOT / "android" / "app" / "src" / "main"
MANIFEST = MAIN / "AndroidManifest.xml"
RES = MAIN / "res"

if not MANIFEST.exists():
    sys.exit("android/ not found - run `npx cap add android` first")

# 1) manifest
m = MANIFEST.read_text(encoding="utf-8")
additions = []
if "android.permission.RECORD_AUDIO" not in m:
    additions.append('    <uses-permission android:name="android.permission.RECORD_AUDIO" />')
if "android.permission.SCHEDULE_EXACT_ALARM" not in m:
    # alarms at the exact minute (Android 12+ asks the user via "Alarms & reminders")
    additions.append('    <uses-permission android:name="android.permission.SCHEDULE_EXACT_ALARM" />')
if "android.hardware.microphone" not in m:
    additions.append('    <uses-feature android:name="android.hardware.microphone" android:required="false" />')
if "android.speech.RecognitionService" not in m:
    additions.append(
        "    <queries>\n"
        "        <intent>\n"
        '            <action android:name="android.speech.RecognitionService" />\n'
        "        </intent>\n"
        "    </queries>"
    )
if additions:
    if m.count("</manifest>") != 1:
        sys.exit("unexpected AndroidManifest.xml layout")
    m = m.replace("</manifest>", "\n    <!-- OptiLife microphone / speech recognition -->\n" + "\n".join(additions) + "\n</manifest>")
    MANIFEST.write_text(m, encoding="utf-8")
for need in ("android.permission.RECORD_AUDIO", "android.speech.RecognitionService"):
    if need not in MANIFEST.read_text(encoding="utf-8"):
        sys.exit("manifest patch failed: " + need)
print("manifest: RECORD_AUDIO + microphone feature + RecognitionService query OK")

# 2) original icons / splash
src = ROOT / "app-res"
n = 0
for f in src.rglob("*.png"):
    dst = RES / f.relative_to(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(f, dst)
    n += 1
print(f"resources: copied {n} original icon/splash PNGs")

# 3) adaptive icon -> original layers
adaptive = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
    '    <background android:drawable="@mipmap/ic_launcher_background"/>\n'
    '    <foreground>\n'
    '        <inset android:drawable="@mipmap/ic_launcher_foreground" android:inset="16.7%"/>\n'
    '    </foreground>\n'
    "</adaptive-icon>\n"
)
any_dir = RES / "mipmap-anydpi-v26"
any_dir.mkdir(parents=True, exist_ok=True)
for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
    (any_dir / name).write_text(adaptive, encoding="utf-8")
# the template also defines @color/ic_launcher_background; a mipmap of the same name is a different resource type, so no clash
print("adaptive icon: OK")
