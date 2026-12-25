"""أداة إنقاذ ATRONIX VF-01 Pro: تنتظر دخول اللوحة وضع التحميل ثم تعيد كل شيء تلقائياً.

تُستخدم عندما لا ترد اللوحة على المنفذ التسلسلي إطلاقاً (لا REPL ولا سجل إقلاع).

الاستخدام:
    python tools/recover_flash.py --port COM7 --mp "C:/Users/mo/Downloads/ESP32_GENERIC-v1.29.0.bin"

ثم — أثناء ظهور رسالة الانتظار — اضغط مطوّلاً زر BOOT في اللوحة واضغط ضغطة
قصيرة على زر EN/RST ثم أفلت BOOT. الأداة تلتقط الشريحة وتكمل وحدها:

    1) تتعرّف على الشريحة وتطبع MAC وحجم الفلاش
    2) تحرق MicroPython (مع --erase لمسح الفلاش كاملاً عند تلف نظام الملفات)
    3) ترفع كل وحدات .mpy والأصول و main.py
    4) تشغّل اختبار الألوان tft_test.py للتحقق من توصيل الشاشة

ملاحظة: --erase يمسح config.json و stats.json (رصيد الخزان والعبوات والمبيعات).
بدونها تبقى البيانات كما هي.
"""
import argparse
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

UPLOAD = (
    "fault_codes.mpy", "app_core.mpy", "tft_drv.mpy", "cfg_util.mpy", "ops_log.mpy",
    "api_ops.mpy", "admin_api.mpy", "admin_ota.mpy", "admin_ext.mpy",
    "net_web.mpy", "net_setup.mpy",
    "ui_screens.mpy", "ui_idle.mpy", "ui_set.mpy",
    "ui_a.mpy", "ui_menu.mpy", "ui_m.mpy",
    "ui_b.mpy", "ui_c.mpy", "ui_d.mpy", "ui_dcfg.mpy",
    "ui_e.mpy", "ui_f.mpy", "ui_w.mpy",
    "assets.bin", "ar_pack.bin",
    "lb_a_ico.bin", "lb_a_logo.bin", "lb_cip_due.bin",
    "lb_kp_rng.bin", "lb_no_bot.bin", "lb_u_wake.bin",
    "admin.html.gz", "tft_test.py", "main.py",
)


def esptool(port, *args, check=True):
    cmd = [sys.executable, "-m", "esptool", "--port", port] + list(args)
    print("  $ " + " ".join(cmd[3:]))
    r = subprocess.run(cmd, cwd=ROOT)
    if check and r.returncode != 0:
        raise SystemExit("esptool فشل: %s" % " ".join(args))
    return r.returncode


def wait_for_bootloader(port, minutes):
    """يحاول الاتصال بالـ ROM bootloader حتى ينجح أو تنتهي المهلة."""
    print()
    print("=" * 62)
    print("  اضغط مطوّلاً على زر BOOT، ثم ضغطة قصيرة على EN/RST، ثم أفلت BOOT")
    print("  (اللوحة لن تُقلع وحدها — هذا يُدخلها وضع التحميل)")
    print("=" * 62)
    print()
    deadline = time.time() + minutes * 60
    attempt = 0
    while time.time() < deadline:
        attempt += 1
        rc = esptool(port, "--before", "no-reset", "--connect-attempts", "1",
                     "chip-id", check=False)
        if rc == 0:
            print("\n>>> اللوحة دخلت وضع التحميل بعد %d محاولة.\n" % attempt)
            return True
        left = int(deadline - time.time())
        print("  ... لا استجابة (باقٍ %d ثانية) — أعد ضغط BOOT + EN\n" % max(0, left))
        time.sleep(1.5)
    return False


def put(port, name):
    r = subprocess.run([sys.executable, "mpy.py", port, "put", name],
                       cwd=ROOT, capture_output=True, text=True)
    ok = r.returncode == 0
    print("  %s %s" % ("OK " if ok else "FAIL", name))
    if not ok:
        print("      " + (r.stderr or r.stdout).strip()[-200:])
    return ok


def main():
    ap = argparse.ArgumentParser(description="ATRONIX VF-01 Pro recovery flasher")
    ap.add_argument("--port", default="COM7")
    ap.add_argument("--mp", default="", help="مسار صورة MicroPython (.bin)")
    ap.add_argument("--erase", action="store_true",
                    help="مسح الفلاش كاملاً (يحذف الإعدادات والإحصائيات)")
    ap.add_argument("--wait-minutes", type=float, default=3.0)
    ap.add_argument("--skip-upload", action="store_true")
    ap.add_argument("--test", action="store_true", help="تشغيل اختبار الألوان بعد الرفع")
    ap.add_argument("--test-only", action="store_true",
                    help="رفع tft_test.py وحده وتشغيله: فحص أسلاك الشاشة بأسرع طريق")
    args = ap.parse_args()

    if args.test_only:
        args.skip_upload = True
        args.test = True

    if args.mp and not os.path.isfile(args.mp):
        raise SystemExit("صورة MicroPython غير موجودة: %s" % args.mp)

    if not wait_for_bootloader(args.port, args.wait_minutes):
        print()
        print("لم تدخل اللوحة وضع التحميل خلال المهلة.")
        print("لو لم يتغيّر شيء مع BOOT+EN فالمشكلة في التغذية أو في خط TX0،")
        print("وليست في الكود — لا يمكن لأي برنامج أن يعمل على شريحة لا تُقلع.")
        return 1

    if args.mp:
        if args.erase:
            print("\n--- مسح الفلاش ---")
            esptool(args.port, "--before", "no-reset", "--after", "no-reset", "erase-flash")
        print("\n--- حرق MicroPython ---")
        esptool(args.port, "--baud", "460800", "--before", "no-reset", "--after", "hard-reset",
                "write-flash", "-z", "0x1000", args.mp)
        print("  انتظار إقلاع MicroPython...")
        time.sleep(4)

    if args.test_only:
        print()
        print("--- رفع ملف الاختبار وحده ---")
        if not put(args.port, "tft_test.py"):
            return 1
    elif not args.skip_upload:
        print("\n--- رفع الفيرموير ---")
        missing = [f for f in UPLOAD if not os.path.isfile(os.path.join(ROOT, f))]
        if missing:
            print("  ملفات ناقصة (شغّل البناء أولاً): %s" % ", ".join(missing))
        failed = [f for f in UPLOAD if f not in missing and not put(args.port, f)]
        if failed:
            print("\n  فشل رفع: %s" % ", ".join(failed))
            return 1

    if args.test:
        print("\n--- اختبار ألوان الشاشة ---")
        subprocess.run([sys.executable, "mpy.py", args.port, "exec", "import tft_test"],
                       cwd=ROOT)

    print("\nتم. أعد تشغيل اللوحة لتعمل على الفيرموير الجديد.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
