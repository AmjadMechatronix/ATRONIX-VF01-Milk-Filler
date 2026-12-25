# مرحلة 7: عوّامة الخزان (GPIO35) وكشف الكوب (GPIO36)
# مهم: الرجلان دخل-فقط ولا شدّ داخلي فيهما.
#       كل واحدة تحتاج مقاومة 10k إلى 3.3V، والحساس يسحبها إلى GND.
# التشغيل:  import t7_sens
import time
from machine import Pin

PIN_FLOAT, PIN_CUP = 35, 36
RUN_S = 40


def run(secs=RUN_S):
    f = Pin(PIN_FLOAT, Pin.IN)
    c = Pin(PIN_CUP, Pin.IN)
    print("حرّك العوّامة وضع/ارفع الكوب. المتوقع: تغيّر القيمة بين 1 و 0.")
    print("قراءة ثابتة 0 أو قيم عشوائية = مقاومة الشد 10k إلى 3.3V ناقصة.")
    lf, lc = -1, -1
    chg_f = chg_c = 0
    t_end = time.ticks_add(time.ticks_ms(), secs * 1000)
    while time.ticks_diff(t_end, time.ticks_ms()) > 0:
        vf, vc = f.value(), c.value()
        if vf != lf or vc != lc:
            print("  float=%d  cup=%d" % (vf, vc))
            if lf >= 0 and vf != lf:
                chg_f += 1
            if lc >= 0 and vc != lc:
                chg_c += 1
            lf, lc = vf, vc
        time.sleep_ms(60)
    print("انتهى. تغيّرات العوّامة=%d  تغيّرات الكوب=%d" % (chg_f, chg_c))
    if chg_f == 0:
        print("! العوّامة لم تتغير — راجع سلكها ومقاومة الشد.")
    if chg_c == 0:
        print("! حساس الكوب لم يتغير — راجع سلكه ومقاومة الشد.")


run()
