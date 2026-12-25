"""نسخ احتياطي ثم مسح قسم نظام الملفات في لوحة ATRONIX VF-01 Pro.

يُستخدم عندما يصير config.json تالفاً بدرجة تمنع إقلاع الفيرموير أو تسدّ
المنفذ التسلسلي (مثل إسناد الطنّان إلى GPIO1 = UART0 TX)، فلا يبقى طريق
لتعديله لأن الـ REPL نفسه لا يفتح.

لا يمسّ هذا السكربت الـ bootloader ولا صورة MicroPython: يمسح قسم الملفات
وحده، فتُقلع اللوحة بنظام ملفات فارغ بلا main.py، فيفتح الـ REPL ويمكن رفع
الفيرموير من جديد.

الاستخدام:
    python tools/reset_fs.py --port COM7

ثم اضغط مطوّلاً BOOT، واضغط ضغطة قصيرة على EN/RST، ثم أفلت BOOT.

يُفقد: رصيد الخزان، عدد العبوات، المبيعات، بيانات الواي فاي، والأسعار
المخصصة. تُحفظ نسخة خام من القسم قبل المسح، ولا يجري المسح إلا بعد التحقق
من اكتمال حجم النسخة.
"""
import argparse
import os
import struct
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def esp(port, *args, cap=True):
    return subprocess.run([sys.executable, "-m", "esptool", "--port", port] + list(args),
                          capture_output=cap, text=True, cwd=ROOT)


def wait_download(port, minutes):
    print("بانتظار وضع التحميل: اضغط مطوّلاً BOOT، ضغطة قصيرة EN، ثم أفلت BOOT", flush=True)
    deadline = time.time() + minutes * 60
    while time.time() < deadline:
        if esp(port, "--before", "no-reset", "--after", "no-reset",
               "--connect-attempts", "1", "flash-id").returncode == 0:
            print("تم الاتصال باللوحة.", flush=True)
            return True
        print("  ... لا استجابة، أعد الضغط (باقٍ %ds)"
              % max(0, int(deadline - time.time())), flush=True)
        time.sleep(1.5)
    return False


def read_partitions(port, out):
    for attempt in range(4):
        if esp(port, "--before", "no-reset", "--after", "no-reset", "--baud", "115200",
               "read-flash", "0x8000", "0x1000", out).returncode == 0 and os.path.exists(out):
            break
        print("  إعادة قراءة جدول الأقسام (%d)" % (attempt + 1), flush=True)
        time.sleep(1)
    else:
        return []
    data = open(out, "rb").read()
    parts = []
    for i in range(0, len(data), 32):
        e = data[i:i + 32]
        if len(e) < 32 or e[:2] != b"\xaa\x50":
            break
        ptype, sub, off, size = struct.unpack("<BBII", e[2:12])
        label = e[12:28].split(b"\x00")[0].decode("ascii", "replace")
        parts.append((label, ptype, sub, off, size))
        print("  %-10s type=%d sub=0x%02X off=0x%06X size=%dKB"
              % (label, ptype, sub, off, size // 1024), flush=True)
    return parts


def main():
    ap = argparse.ArgumentParser(description="ATRONIX VF-01 Pro filesystem reset")
    ap.add_argument("--port", default="COM7")
    ap.add_argument("--backup-dir", default=os.path.join(ROOT, "backup"))
    ap.add_argument("--wait-minutes", type=float, default=4.0)
    ap.add_argument("--backup-only", action="store_true", help="انسخ بلا مسح")
    args = ap.parse_args()

    os.makedirs(args.backup_dir, exist_ok=True)
    if not wait_download(args.port, args.wait_minutes):
        print("\nلم تدخل اللوحة وضع التحميل. لم يُمسح شيء.")
        return 1

    parts = read_partitions(args.port, os.path.join(args.backup_dir, "partitions.bin"))
    if not parts:
        print("تعذّرت قراءة جدول الأقسام. لم يُمسح شيء.")
        return 1
    fs = ([p for p in parts if p[1] == 1 and p[2] in (0x81, 0x82, 0x83)]
          or [p for p in parts if p[0] in ("vfs", "storage", "ffat")])
    if not fs:
        print("لا يوجد قسم نظام ملفات. لم يُمسح شيء.")
        return 1

    label, _, _, off, size = fs[0]
    print("\nقسم الملفات '%s' @0x%06X بحجم %dKB" % (label, off, size // 1024), flush=True)

    bak = os.path.join(args.backup_dir, "vfs_%s_%s.bin" % (label, time.strftime("%Y%m%d_%H%M%S")))
    print("--- نسخ احتياطي ---", flush=True)
    esp(args.port, "--before", "no-reset", "--after", "no-reset", "--baud", "460800",
        "read-flash", hex(off), hex(size), bak, cap=False)
    if not os.path.exists(bak) or os.path.getsize(bak) != size:
        print("النسخة الاحتياطية ناقصة — أُلغي المسح.")
        return 1
    print("النسخة: %s (%d بايت)" % (bak, size), flush=True)

    if args.backup_only:
        print("--backup-only: لم يُمسح شيء.")
        return 0

    print("\n--- مسح قسم الملفات ---", flush=True)
    esp(args.port, "--before", "no-reset", "--after", "hard-reset", "--baud", "460800",
        "erase-region", hex(off), hex(size), cap=False)
    print("\nتم المسح وأُعيد تشغيل اللوحة. الـ REPL يجب أن يرد الآن:")
    print("  python mpy.py %s exec \"print('hello')\"" % args.port)
    print("ثم ارفع الفيرموير كاملاً:")
    print("  python tools/recover_flash.py --port %s" % args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
