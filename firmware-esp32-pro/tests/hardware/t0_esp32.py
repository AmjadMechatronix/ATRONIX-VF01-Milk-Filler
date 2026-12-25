# مرحلة 0: فحص صحة شريحة ESP32 نفسها — ATRONIX VF-01 Pro
#
# يُشغَّل و**اللوحة مفصولة عن كل شيء**: لا شاشة، لا أزرار، لا درايفر، لا لمبات.
# USB وحده. أي سلك متصل يُفسد النتيجة لأن حمله يظهر كرجل تالفة.
#
#   import t0_esp32                 الفحص الأساسي: كل الأرجل + سبب آخر إقلاع
#   t0_esp32.loop(21, 19)           فحص القيادة: سلك واحد بين رجلين
#   t0_esp32.adc(34)                فحص ADC: جمبر من 34 إلى 3V3 ثم إلى GND
#
# المبدأ: رجل سليمة وحرّة تقرأ 1 مع الشدّ الداخلي علويًا و0 سفليًا. رجل
# تقرأ 0 في الحالتين = مشدودة إلى GND (أو تالفة)، و1 في الحالتين = مشدودة
# إلى 3.3V. هذا الفحص بالضبط هو ما كشف أن GPIO2 ميتة على هذه اللوحة.
import gc
import sys
import time
from machine import Pin

try:
    import pins
    USED = list(pins.used())
    SRC = "pins.py"
except ImportError:
    USED = [4, 5, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 25, 26, 27, 32, 33, 34]
    SRC = "قائمة مكتوبة في هذا الملف"

IN_ONLY = (34, 35, 36, 37, 38, 39)
NAMES = {
    4: "TFT MOSI", 5: "زر رجوع", 13: "لمبة تنبيه", 14: "مضخة LPWM",
    15: "TFT RESET", 16: "TFT DC", 17: "زر موافق", 18: "زر أسفل",
    19: "زر يمين", 21: "زر أعلى", 22: "TFT MISO", 23: "زر يسار",
    25: "مضخة RPWM", 26: "TFT CS", 27: "مضخة EN", 32: "TFT SCK",
    33: "لمبة تشغيل", 34: "مقاومة متغيرة",
}
RESET_CAUSE = {1: "تشغيل كهرباء (أو انهيار جهد)", 2: "إعادة تشغيل صلبة",
               3: "مراقب الحراسة WDT", 4: "استيقاظ من نوم عميق",
               5: "إعادة تشغيل ناعمة"}


def _pull(g):
    u = Pin(g, Pin.IN, Pin.PULL_UP)
    time.sleep_ms(6)
    vu = u.value()
    d = Pin(g, Pin.IN, Pin.PULL_DOWN)
    time.sleep_ms(6)
    return vu, d.value()


def info():
    print("=" * 56)
    print("الشريحة :", sys.implementation._machine)
    print("MicroPython:", ".".join(str(x) for x in sys.implementation.version))
    try:
        import machine
        c = machine.reset_cause()
        print("سبب آخر إقلاع: %s (%d)" % (RESET_CAUSE.get(c, "غير معروف"), c))
        if c == 1:
            print("  تنبيه: الرمز 1 يظهر أيضًا عند انهيار جهد التغذية، لا عند")
            print("  تشغيل الكهرباء فقط. إن ظهر وأنت لم تفصل الكهرباء فالتغذية ضعيفة.")
        elif c == 3:
            print("  مراقب الحراسة: عملية في الفيرموير تجاوزت 20 ثانية بلا تنفّس.")
        print("تردد المعالج: %d MHz" % (machine.freq() // 1000000))
    except Exception as e:
        print("machine:", e)
    gc.collect()
    print("ذاكرة بايثون الحرة: %d بايت" % gc.mem_free())
    try:
        import os
        st = os.statvfs("/")
        print("قسم الملفات الحر: %d بايت" % (st[0] * st[3]))
    except Exception:
        pass


def scan():
    print("=" * 56)
    print("فحص %d رجلًا  (المصدر: %s)" % (len(USED), SRC))
    print("اللوحة يجب أن تكون مفصولة عن كل شيء — USB وحده.")
    print("-" * 56)
    bad = []
    for g in sorted(USED):
        nm = NAMES.get(g, "")
        if g in IN_ONLY:
            vu, vd = _pull(g)
            # 34-39 بلا شدّ داخلي: تعوم ولا تتبع الشدّ. أي قراءة مقبولة.
            print("  GPIO%-2d %-14s up=%d dn=%d  دخل فقط — لا شدّ داخلي، لا حكم"
                  % (g, nm, vu, vd))
            continue
        vu, vd = _pull(g)
        if vu == 1 and vd == 0:
            st = "سليمة"
        elif vu == 0 and vd == 0:
            st = "! مشدودة إلى GND أو تالفة"
            bad.append(g)
        elif vu == 1 and vd == 1:
            st = "! مشدودة إلى 3.3V"
            bad.append(g)
        else:
            st = "! قراءة معكوسة — غير مفهومة"
            bad.append(g)
        print("  GPIO%-2d %-14s up=%d dn=%d  %s" % (g, nm, vu, vd, st))
    print("-" * 56)
    if bad:
        print("أرجل مشكوك فيها:", bad)
        print("مع فصل كل الأسلاك فهذا يعني الرجل نفسها تالفة على اللوحة.")
        print("الحل: انقل وظيفتها إلى رجل حرة وعدّل الرقم في firmware/pins.py.")
    else:
        print("كل الأرجل القابلة للحكم سليمة. الشريحة بخير.")
    return bad


def loop(a, b):
    """فحص قدرة الإخراج: ضع سلكًا واحدًا بين الرجلين ثم شغّل.
    يقود كل واحدة ويقرأ الأخرى في الاتجاهين."""
    print("=" * 56)
    print("فحص قيادة GPIO%d <-> GPIO%d — يلزم سلك بينهما" % (a, b))
    ok = True
    for src, dst in ((a, b), (b, a)):
        if src in IN_ONLY:
            print("  GPIO%d دخل فقط ولا تقود — تُتخطّى" % src)
            continue
        o = Pin(src, Pin.OUT)
        i = Pin(dst, Pin.IN)
        res = []
        for lvl in (0, 1, 0, 1):
            o.value(lvl)
            time.sleep_ms(5)
            res.append(i.value())
        good = res == [0, 1, 0, 1]
        ok = ok and good
        print("  GPIO%-2d يقود -> GPIO%-2d يقرأ %s  %s"
              % (src, dst, res, "سليم" if good else "! فاشل"))
        Pin(src, Pin.IN)
    print("النتيجة:", "الرجلان تقودان وتقرآن سليمتين" if ok
          else "! خلل — راجع السلك أولًا ثم اشكُك في الرجل")
    return ok


def adc(g=34, n=16):
    """فحص المدخل التناظري. جرّبه مرتين: جمبر من الرجل إلى 3V3 ثم إلى GND."""
    from machine import ADC
    a = ADC(Pin(g))
    a.atten(ADC.ATTN_11DB)
    s = 0
    for _ in range(n):
        s += a.read()
        time.sleep_ms(5)
    raw = s // n
    print("GPIO%d raw=%d  (~%.2f V)  pct=%d%%" % (g, raw, raw * 3.3 / 4095,
                                                  raw * 100 // 4095))
    print("  المتوقع: ~4095 مع جمبر إلى 3V3، و~0 مع جمبر إلى GND.")
    print("  قراءة ثابتة في الحالتين = المدخل التناظري تالف أو السلك مفصول.")
    return raw


info()
scan()
print("")
print("فحوص إضافية اختيارية:")
print("  t0_esp32.loop(21, 19)   سلك بين رجلين — يفحص قدرة الإخراج")
print("  t0_esp32.adc(34)        جمبر إلى 3V3 ثم إلى GND — يفحص ADC")
