# ========================================================
# كود بسيط جداً لفحص حساس التدفق عند النفخ (ESP32)
# يفحص GPIO 34 و GPIO 32 في نفس الوقت لمعرفة مكان السلك فوراً
# ========================================================
import time
from machine import Pin

# إعداد المنفذين 34 و 32
pin34 = Pin(34, Pin.IN)
pin32 = Pin(32, Pin.IN, Pin.PULL_UP)

count34 = 0
count32 = 0

def isr34(p):
    global count34
    count34 += 1

def isr32(p):
    global count32
    count32 += 1

pin34.irq(trigger=Pin.IRQ_FALLING, handler=isr34)
pin32.irq(trigger=Pin.IRQ_FALLING, handler=isr32)

print("\n==================================================")
print("  بدأ الفحص: انفخ في حساس التدفق الآن بقوة...")
print("  (اضغط Ctrl + C في أي وقت للتوقف)")
print("==================================================\n")

try:
    while True:
        # طباعة القراءة وعدد النبضات كل 300 ملي ثانية
        print("GPIO 34: [القيمة=%d | النبضات=%d]   ||   GPIO 32: [القيمة=%d | النبضات=%d]" % (
            pin34.value(), count34, pin32.value(), count32))
        time.sleep_ms(300)
except KeyboardInterrupt:
    print("\n--- تم إيقاف الفحص ---")
    print("النتيجة النهائية:")
    print("  نبضات GPIO 34 = %d" % count34)
    print("  نبضات GPIO 32 = %d" % count32)
