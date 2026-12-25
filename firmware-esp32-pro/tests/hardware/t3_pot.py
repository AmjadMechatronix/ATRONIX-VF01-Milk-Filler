# مرحلة 3: المقاومة المتغيرة 10k على GPIO34 (ADC1)
# التوصيل: طرف ← 3.3V ، الوسط ← GPIO34 ، طرف ← GND. لا مقاومة على خط الوسط.
# التشغيل:  import t3_pot
import time
from machine import Pin, ADC

PIN_POT = 34
# أرقام الأرجل أعلاه احتياطية فقط. إن وُجد pins.py على اللوحة فهو المصدر،
# فلا يتخلّف هذا الملف عن الفيرموير إذا تغيّرت رجل.
try:
    import pins
    PIN_POT = pins.POT
    print("الأرجل من pins.py")
except ImportError:
    print("pins.py غير موجود — أستخدم الأرقام المكتوبة في هذا الملف")

RUN_S = 30


def run(secs=RUN_S):
    a = ADC(Pin(PIN_POT))
    a.atten(ADC.ATTN_11DB)
    print("لِف المقاومة من أقصى اليسار إلى أقصى اليمين ببطء.")
    print("المتوقع: raw من ~0 إلى ~4095 و pct من 0 إلى 100 بتدرج سلس.")
    lo, hi = 4095, 0
    t_end = time.ticks_add(time.ticks_ms(), secs * 1000)
    while time.ticks_diff(t_end, time.ticks_ms()) > 0:
        s = 0
        for _ in range(8):
            s += a.read()
        raw = s // 8
        lo = min(lo, raw); hi = max(hi, raw)
        bar = "#" * (raw * 24 // 4095)
        print("raw=%4d  pct=%3d%%  |%-24s|" % (raw, raw * 100 // 4095, bar))
        time.sleep_ms(250)
    span = hi - lo
    print("انتهى. أدنى=%d  أقصى=%d  المدى=%d" % (lo, hi, span))
    if span < 3000:
        print("! المدى ضيق. أسباب محتملة: مقاومة على خط الوسط، أو طرف 3.3V/GND مفصول،")
        print("  أو المقاومة قيمتها أصغر بكثير من 10k.")
    else:
        print("المدى سليم.")


run()
