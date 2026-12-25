# مرحلة 6: الطنان النشط على GPIO32
# التوصيل: + ← GPIO22 ، − ← GND. (طنان نشط 3.3V، لا يحتاج PWM)
# لا تضعه على GPIO32 أبدًا: تلك خط ساعة SPI للشاشة.
# التشغيل:  import t6_buzz
import time
from machine import Pin

PIN_BUZ = 22        # كانت 32 قبل أن تأخذها SCK
try:
    import pins
    PIN_BUZ = pins.BUZZER
    print("الرجل من pins.py")
except ImportError:
    print("pins.py غير موجود — أستخدم الرقم المكتوب هنا")


def run():
    b = Pin(PIN_BUZ, Pin.OUT, value=0)
    print("المتوقع: 3 صفارات قصيرة ثم صفارة طويلة.")
    for i in range(3):
        b.value(1); time.sleep_ms(80)
        b.value(0); time.sleep_ms(220)
    b.value(1); time.sleep_ms(600)
    b.value(0)
    print("انتهى. لا صوت؟ اعكس أطراف الطنان، أو هو طنان سلبي يحتاج PWM.")


run()
