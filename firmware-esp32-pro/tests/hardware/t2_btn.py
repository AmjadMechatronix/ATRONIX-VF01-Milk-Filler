# مرحلة 2: الأزرار الستة — ATRONIX VF-01 Pro
# التوصيل: كل زر بين رجله و GND. لا مقاومات (الشدّ داخلي).
# التشغيل في Thonny:  import t2_btn
import time
from machine import Pin

PINS = (("BACK", 5), ("UP", 21), ("RIGHT", 19), ("DOWN", 18), ("LEFT", 23), ("OK", 17))
# أرقام الأرجل أعلاه احتياطية فقط. إن وُجد pins.py على اللوحة فهو المصدر،
# فلا يتخلّف هذا الملف عن الفيرموير إذا تغيّرت رجل.
try:
    import pins
    PINS = (("BACK", pins.BTN_BACK), ("UP", pins.BTN_UP), ("RIGHT", pins.BTN_RIGHT),
            ("DOWN", pins.BTN_DOWN), ("LEFT", pins.BTN_LEFT), ("OK", pins.BTN_OK))
    print("الأرجل من pins.py")
except ImportError:
    print("pins.py غير موجود — أستخدم الأرقام المكتوبة في هذا الملف")

RUN_S = 60


def run(secs=RUN_S):
    btn = [(name, Pin(g, Pin.IN, Pin.PULL_UP), g) for name, g in PINS]
    time.sleep_ms(50)
    print("اضغط كل زر مرة. المتوقع: اسم الزر الصحيح عند كل ضغطة.")
    for name, p, g in btn:
        print("  %-6s GPIO%-2d = %d  (يجب أن تكون 1 وأنت غير ضاغط)" % (name, g, p.value()))
    stuck = [n for n, p, g in btn if p.value() == 0]
    if stuck:
        print("! هذه الأزرار تقرأ 0 بلا ضغط — قصر مع GND أو زر عالق:", stuck)

    last = {n: 1 for n, p, g in btn}
    seen = set()
    t_end = time.ticks_add(time.ticks_ms(), secs * 1000)
    while time.ticks_diff(t_end, time.ticks_ms()) > 0:
        for name, p, g in btn:
            v = p.value()
            if v != last[name]:
                time.sleep_ms(30)
                if p.value() == v:
                    if v == 0:
                        print("  ضغط:", name, "GPIO%d" % g)
                        seen.add(name)
                    last[name] = v
        time.sleep_ms(10)
    missing = [n for n, g in PINS if n not in seen]
    print("انتهى. عملت:", sorted(seen) or "لا شيء")
    if missing:
        print("! لم تُسجَّل:", missing, "— راجع سلك الزر أو وصلة GND.")
    else:
        print("كل الأزرار الستة سليمة.")


run()
