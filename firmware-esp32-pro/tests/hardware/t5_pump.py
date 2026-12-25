# مرحلة 5: المضخة عبر BTS7960 — اختبار حركة قصيرة ومنخفضة
# التوصيل: RPWM←GPIO25 ، LPWM←GPIO14 ، R_EN+L_EN←GPIO27 ، VCC منطق 5V ،
#          B+/B− = 12V ، M+/M− للمضخة ، أرضية مشتركة.
#          و10k شد سفلي من كل من 25 و14 و27 إلى GND.
#
# لا يبدأ تلقائيًا. شغّله بنفسك بعد تثبيت الخرطوم:
#     import t5_pump
#     t5_pump.run()          # 35% لمدة ثانيتين
#     t5_pump.run(50, 3)     # 50% لمدة 3 ثوانٍ
#     t5_pump.stop()         # إيقاف فوري في أي لحظة
import time
from machine import Pin, PWM

PIN_RPWM, PIN_LPWM, PIN_EN = 25, 14, 27
# أرقام الأرجل أعلاه احتياطية فقط. إن وُجد pins.py على اللوحة فهو المصدر،
# فلا يتخلّف هذا الملف عن الفيرموير إذا تغيّرت رجل.
try:
    import pins
    PIN_RPWM, PIN_LPWM, PIN_EN = pins.RPWM, pins.LPWM, pins.MOTOR_EN
    print("الأرجل من pins.py")
except ImportError:
    print("pins.py غير موجود — أستخدم الأرقام المكتوبة في هذا الملف")

FREQ = 20000        # فوق نطاق السمع: 1000Hz كانت تجعل المضخة تصفر
try:
    import pins
    FREQ = pins.PWM_FREQ
except ImportError:
    pass
MAX_PCT = 60          # سقف أمان لهذا الاختبار
MAX_SECS = 5

_r = _l = _en = None


def _io():
    global _r, _l, _en
    if _en is None:
        _en = Pin(PIN_EN, Pin.OUT, value=0)
        _r = PWM(Pin(PIN_RPWM), freq=FREQ, duty=0)
        _l = PWM(Pin(PIN_LPWM), freq=FREQ, duty=0)
    return _r, _l, _en


def stop():
    r, l, en = _io()
    r.duty(0); l.duty(0)
    en.value(0)
    print("متوقفة. EN=0")


def run(pct=35, secs=2):
    pct = max(10, min(int(pct), MAX_PCT))
    secs = max(1, min(int(secs), MAX_SECS))
    r, l, en = _io()
    r.duty(0); l.duty(0)
    print("تشغيل بـ %d%% لمدة %d ثانية. أوقف بـ Ctrl+C ثم t5_pump.stop()" % (pct, secs))
    try:
        en.value(1)
        time.sleep_ms(30)
        target = pct * 1023 // 100
        for d in range(0, target + 1, max(1, target // 20)):   # تصعيد ناعم
            r.duty(d)
            time.sleep_ms(40)
        r.duty(target)
        time.sleep(secs)
        for d in range(target, -1, -max(1, target // 20)):      # تنزيل ناعم
            r.duty(d)
            time.sleep_ms(40)
    finally:
        stop()
    print("انتهى. لا تدور؟ راجع: VCC منطق 5V للدرايفر، EN=GPIO27 موصولة لـ R_EN و L_EN،")
    print("        12V على B+/B−، والأرضية المشتركة. لا تلمس LPWM و RPWM معًا.")


print("جاهز. نفّذ:  t5_pump.run()   أو   t5_pump.stop()")
