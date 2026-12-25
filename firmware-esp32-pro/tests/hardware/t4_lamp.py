# مرحلة 4: لمبة التشغيل (GPIO33) ولمبة التنبيه (GPIO13)
# التوصيل لكل لمبة: GPIO ← 220Ω ← بوابة IRLZ44N ، و10k من البوابة إلى GND ،
#                   المصدر → GND ، اللمبة بين 12V والمصرف ، دايود 1N4007 على اللمبة.
# لا توصيل مباشر للمبة على رجل ESP32.
# التشغيل:  import t4_lamp
import time
from machine import Pin

PIN_RUN, PIN_ALM = 33, 13
# أرقام الأرجل أعلاه احتياطية فقط. إن وُجد pins.py على اللوحة فهو المصدر،
# فلا يتخلّف هذا الملف عن الفيرموير إذا تغيّرت رجل.
try:
    import pins
    PIN_RUN, PIN_ALM = pins.LAMP_RUN, pins.LAMP_ALM
    print("الأرجل من pins.py")
except ImportError:
    print("pins.py غير موجود — أستخدم الأرقام المكتوبة في هذا الملف")



def run():
    r = Pin(PIN_RUN, Pin.OUT, value=0)
    a = Pin(PIN_ALM, Pin.OUT, value=0)
    print("المتوقع: لمبة التشغيل وحدها، ثم التنبيه وحدها، ثم الاثنتان، ثم انطفاء.")
    for name, on in (("تشغيل", (1, 0)), ("تنبيه", (0, 1)), ("الاثنتان", (1, 1)), ("انطفاء", (0, 0))):
        r.value(on[0]); a.value(on[1])
        print("  %s  run=%d alm=%d" % (name, on[0], on[1]))
        time.sleep_ms(1500)
    print("انتهى. لمبة لا تضيء؟ قس جهد البوابة (يجب ~3.3V عند التشغيل)")
    print("        ولا تنسَ أن مصدر الموسفت والـ ESP32 على أرضية مشتركة.")


run()
