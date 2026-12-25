"""بناء الفيرموير ورفعه إلى اللوحة بأمر واحد.

  python tools/deploy.py --build                 بناء فقط إلى build/
  python tools/deploy.py --port COM7             بناء ورفع ما تغيّر فقط
  python tools/deploy.py --port COM7 --all       رفع كل شيء ولو لم يتغيّر
  python tools/deploy.py --port COM7 --run       ثم إقلاع وطباعة خرج اللوحة
  python tools/deploy.py --list                  طباعة ما سيُرفع ولا شيء غير ذلك

يقارن بصمة SHA-256 لكل ملف قبل الرفع فلا يكتب ما هو موجود أصلًا، ويرفع
كل الملفات في جلسة mpremote واحدة: لو فُتحت جلسة لكل ملف لعاد الفيرموير
للعمل بينها وتعارض مع الرفع التالي. main.py يُرفع آخرًا، فلو انقطع الرفع
في المنتصف تبقى اللوحة على نقطة دخول قديمة تعمل بدل نصف تحديث.

لا يلمس config.json ولا stats.json ولا wifi.txt — تلك إعدادات العميل.
"""
import argparse
import hashlib
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fw_layout as L

HASH_CODE = "\n".join((
    "import os,hashlib,binascii",
    "for n in %r:",
    "    try:",
    "        h=hashlib.sha256(); f=open(n,'rb')",
    "        while True:",
    "            b=f.read(1024)",
    "            if not b: break",
    "            h.update(b)",
    "        f.close()",
    "        print(n, binascii.hexlify(h.digest()).decode())",
    "    except OSError:",
    "        print(n, '-')",
))


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(65536)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def build():
    os.makedirs(L.BUILD, exist_ok=True)
    made, failed = [], []
    for m in L.MODULES:
        src = L.module_src(m)
        if not os.path.exists(src):
            failed.append((m, "المصدر غير موجود"))
            continue
        # الاسم النسبي مع cwd=firmware: mpy-cross يضمّن اسم المصدر داخل الملف،
        # فالمسار المطلق يضخّم كل .mpy ~57 بايت ويسرّب مسار جهاز البناء.
        cmd = ([sys.executable, "-m", "mpy_cross"] + list(L.MPY_FLAGS)
               + ["-o", L.module_out(m), m + ".py"])
        p = subprocess.run(cmd, cwd=L.FIRMWARE, text=True, capture_output=True,
                           encoding="utf-8", errors="replace")
        if p.returncode != 0:
            tail = (p.stderr or p.stdout or "?").strip().splitlines()
            failed.append((m, tail[-1] if tail else "?"))
        else:
            made.append(m)
    for m, why in failed:
        print("  FAIL %-14s %s" % (m, why))
    print("[build] %d/%d وحدة إلى build/" % (len(made), len(L.MODULES)))
    if failed:
        raise SystemExit(2)
    return made


def _mpremote(port, args, tries=3, timeout=420):
    """جلسة mpremote واحدة، مع إعادة محاولة: قد تكون اللوحة في منتصف الإقلاع."""
    last = ""
    for _ in range(tries):
        p = subprocess.run([sys.executable, "-m", "mpremote", "connect", port] + args,
                           text=True, capture_output=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
        if p.returncode == 0:
            return p.stdout or ""
        last = (p.stderr or p.stdout or "").strip()
        time.sleep(2)
    raise SystemExit("mpremote فشل بعد %d محاولات: %s" % (tries, last[-400:]))


def board_hashes(port, names):
    """بصمات ما على اللوحة. دفعات من 8 حتى لا تصطدم القراءة الطويلة
    بمراقب مهام ESP-IDF فيعيد تشغيل الشريحة."""
    args = []
    for i in range(0, len(names), 8):
        if args:
            args.append("+")
        args += ["exec", HASH_CODE % (names[i:i + 8],)]
    out = {}
    for line in _mpremote(port, args).splitlines():
        parts = line.split()
        if len(parts) == 2 and len(parts[1]) in (1, 64):
            out[parts[0]] = parts[1]
    return out


def upload(port, force=False, items=None):
    items = items if items is not None else L.deploy_set()
    missing = [n for p, n in items if not os.path.exists(p)]
    if missing:
        print("[upload] ملفات ناقصة محليًا:", missing)
        raise SystemExit(2)
    remote = {} if force else board_hashes(port, [n for p, n in items])
    todo = [(p, n) for p, n in items if force or remote.get(n) != sha(p)]
    if not todo:
        print("[upload] اللوحة محدَّثة — لا شيء يُرفع.")
        return []
    print("[upload] %d ملفًا من %d" % (len(todo), len(items)))
    args = []
    for path, name in todo:
        if args:
            args.append("+")
        args += ["cp", path, ":" + name]
    _mpremote(port, args)
    for path, name in todo:
        print("  %-18s %7d OK" % (name, os.path.getsize(path)))
    return [n for p, n in todo]


def verify(port):
    items = L.deploy_set()
    remote = board_hashes(port, [n for p, n in items])
    bad = [n for p, n in items if remote.get(n) != sha(p)]
    if bad:
        print("[verify] لا تطابق:", bad)
        raise SystemExit(2)
    print("[verify] كل الـ %d ملف مطابق للبصمة." % len(items))


def run(port, secs=25):
    """إقلاع وطباعة ما تقوله اللوحة. مراقب الحراسة يُسلَّح بعد 15 ثانية."""
    print("[run] إقلاع وطباعة %ds" % secs)
    mpy = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mpy.py")
    subprocess.run([sys.executable, mpy, port, "hardreset", str(secs)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port")
    ap.add_argument("--build", action="store_true", help="بناء فقط")
    ap.add_argument("--all", action="store_true", help="رفع كل شيء بلا مقارنة")
    ap.add_argument("--run", action="store_true", help="إقلاع بعد الرفع")
    ap.add_argument("--list", action="store_true", help="طباعة قائمة الرفع والخروج")
    ap.add_argument("--tests", action="store_true",
                    help="ارفع اختبارات tests/hardware إلى اللوحة أيضًا")
    ap.add_argument("--no-verify", action="store_true")
    a = ap.parse_args()

    if a.list:
        for p, n in L.deploy_set():
            print("%s %-18s <- %s" % (" " if os.path.exists(p) else "!",
                                      n, os.path.relpath(p, L.ROOT)))
        print("لا يُرفع أبدًا:", ", ".join(L.BOARD_ONLY))
        return

    if a.tests and a.port:
        print("[tests] رفع اختبارات العتاد")
        upload(a.port, force=a.all, items=L.test_set())
    build()
    if a.build or not a.port:
        if not a.port:
            print("لا منفذ: البناء فقط. أضف --port COM7 للرفع.")
        return
    upload(a.port, force=a.all)
    if not a.no_verify:
        verify(a.port)
    if a.run:
        run(a.port)


if __name__ == "__main__":
    main()
