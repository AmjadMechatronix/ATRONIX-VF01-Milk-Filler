# ============================================================================
# أداة قياس وضبط العبوات الذكية (SmartBottle Profiler) — لضبط السرعة والزمن والنبضات
# طريقة الاستخدام:
#   1. تضع العبوة تحت الفوهة.
#   2. تضغط Enter لبدء الضخ.
#   3. بمجرد امتلاء العبوة تضغط Enter (أو مسافة) للإيقاف الفوري.
#   4. يطبع لك الكود فوراً "بطاقة الإعداد الدقيقة" (السرعة والزمن والنبضات المطلوبة بالملي).
# ============================================================================
import gc, os, time, json, sys
from machine import Pin, PWM, ADC

# محاولة استيراد uselect للقراءة الفورية للمفاتيح بدون تعليق
try:
    import uselect
    has_select = True
except Exception:
    has_select = False

# --- المنافذ المعتمدة ---
PIN_FLOW     = 32   # حساس التدفق YF-S201 (مع مقاومة سحب داخلية)
PIN_RPWM     = 25   # ضخ للأمام
PIN_LPWM     = 14   # تفريغ عكسي
PIN_MOTOR_EN = 27   # تفعيل الدرايفر BTS7960
PIN_POT      = 35   # المقاومة المتغيرة للسرعة (ADC1 CH7)
PIN_LAMP_RUN = 33   # اللمبة الخضراء
CFG_FILE     = "config.json"

# تهيئة الأجهزة
rpwm = PWM(Pin(PIN_RPWM), freq=1000, duty=0)
lpwm = PWM(Pin(PIN_LPWM), freq=1000, duty=0)
motor_en = Pin(PIN_MOTOR_EN, Pin.OUT, value=0)
lamp_run = Pin(PIN_LAMP_RUN, Pin.OUT, value=0)
pot = ADC(Pin(PIN_POT))
pot.atten(ADC.ATTN_11DB)

pulse_count = 0
last_irq_us = 0
MIN_PULSE_US = 2000

def _flow_isr(pin):
    global pulse_count, last_irq_us
    now = time.ticks_us()
    if time.ticks_diff(now, last_irq_us) < MIN_PULSE_US:
        return
    if pin.value() != 0:
        return
    pulse_count += 1
    last_irq_us = now

flow_pin = Pin(PIN_FLOW, Pin.IN, Pin.PULL_UP)
try:
    flow_pin.irq(trigger=Pin.IRQ_FALLING, handler=_flow_isr, hard=True)
except Exception:
    flow_pin.irq(trigger=Pin.IRQ_FALLING, handler=_flow_isr)

def read_pot_speed():
    """قراءة السرعة من المقاومة المتغيرة بتنعيم خماسي"""
    s = sum(pot.read() for _ in range(5)) // 5
    return max(20, min(100, 20 + int((s / 4095.0) * 80)))

def pump_fwd(spd):
    spd = max(0, min(100, int(spd)))
    lpwm.duty(0)
    rpwm.duty(int(spd * 10.23))
    motor_en.value(1)
    lamp_run.value(1)

def pump_stop():
    motor_en.value(0)
    rpwm.duty(0)
    lpwm.duty(0)
    lamp_run.value(0)

# تجهيز مراقب لوحة المفاتيح
spoll = None
if has_select:
    try:
        spoll = uselect.poll()
        spoll.register(sys.stdin, uselect.POLLIN)
    except Exception:
        spoll = None

def check_stop_key():
    """فحص فوري هل ضغط المستخدم Enter أو أي زر لإيقاف المضخة"""
    if spoll:
        try:
            if spoll.poll(0):
                sys.stdin.read(1)
                return True
        except Exception:
            pass
    return False

def flush_input():
    """تفريغ أي ضغطات أزرار قديمة في الذاكرة"""
    if spoll:
        try:
            while spoll.poll(0):
                sys.stdin.read(1)
        except Exception:
            pass

# ============================================================================
# دالة قياس ومعايرة العبوة
# ============================================================================
def profile_bottle():
    global pulse_count
    print("\n" + "=" * 65)
    print("      🎯 أداة قياس وضبط العبوة (SmartBottle Profiler)")
    print("=" * 65)
    
    # 1. إدخال حجم أو اسم العبوة
    bottle_label = input("  1. أدخل سعة أو اسم العبوة (مثلاً: 100 أو 250 أو 500 مل): ").strip()
    if not bottle_label:
        bottle_label = "عبوة مخصصة"
        
    # 2. تحديد السرعة
    s_in = input("  2. حدد سرعة الضخ (20-100) أو اضغط Enter للتحكم من المقاومة المتغيرة: ").strip()
    fixed_spd = None
    if s_in:
        try:
            fixed_spd = max(20, min(100, int(s_in)))
        except Exception:
            fixed_spd = 70
            
    print("\n  >> الاستعداد:")
    print("     - ضع العبوة [%s] فارغة تماماً تحت الفوهة." % bottle_label)
    print("     - ستبدأ المضخة بالضخ فور الضغط على Enter.")
    print("     - بمجرد وصول السائل للعلامة: اضغط Enter (أو Ctrl+C) للإيقاف فوراً!")
    print("-" * 65)
    
    flush_input()
    input("  >> اضغط Enter الآن لبدء الضخ... ")
    flush_input()

    # بدء الضخ والعدادات
    pulse_count = 0
    t0 = time.ticks_ms()
    cur_spd = fixed_spd if fixed_spd is not None else read_pot_speed()
    pump_fwd(cur_spd)

    print("\n  [🟢 المضخة تضخ الآن...] راقب امتلاء العبوة واضغط Enter فوراً عند اكتمالها!\n")

    try:
        while True:
            # فحص هل تم الضغط على Enter للإيقاف
            if check_stop_key():
                break
                
            now = time.ticks_ms()
            elapsed_s = time.ticks_diff(now, t0) / 1000.0
            
            # تحديث السرعة إذا كان يستخدم المقاومة المتغيرة
            if fixed_spd is None:
                cur_spd = read_pot_speed()
                pump_fwd(cur_spd)
                
            p = pulse_count
            print("  ⏱️ جاري الضخ... الوقت = %5.2f ثانية | السرعة = %3d%% | النبضات = %4d" % (
                elapsed_s, cur_spd, p), end="\r")
            
            time.sleep_ms(40)
    except KeyboardInterrupt:
        pass
    finally:
        pump_stop()

    t_end = time.ticks_ms()
    total_time_s = max(0.05, time.ticks_diff(t_end, t0) / 1000.0)
    total_pulses = pulse_count
    
    # سحب عكسي خفيف جداً (0.2 ثانية) لمنع التنقيط بعد الإيقاف
    pump_stop()

    # حساب معدل التدفق
    vol_num = 0.0
    try:
        vol_num = float(''.join(c for c in bottle_label if c.isdigit() or c == '.'))
    except Exception:
        pass

    rate_ml_s = (vol_num / total_time_s) if vol_num > 0 else 0.0
    cal_k = (total_pulses * 1000.0 / vol_num) if (vol_num > 0 and total_pulses > 0) else 0.0

    # طباعة بطاقة الإعداد النهائية الجاهزة للاستخدام
    print("\n\n" + "=" * 65)
    print("        📋 بطاقة الإعداد الدقيقة لعبوتك: [ %s ]" % bottle_label)
    print("=" * 65)
    print("  ⚡ السرعة التي ضخخت بها:         %d%%" % cur_spd)
    print("  ⏱️ الزمن الفعلي لملء العبوة:     %.2f ثانية (بالضبط %d مللي ثانية)" % (
        total_time_s, int(total_time_s * 1000)))
    print("  🌊 عدد نبضات الحساس المسجلة:     %d نبضة" % total_pulses)
    if vol_num > 0:
        print("  🚀 معدل التدفق الفعلي للمضخة:   %.2f مل في الثانية" % rate_ml_s)
        if cal_k > 0:
            print("  📏 معامل نبضات الحساس (cal_k):   %.2f نبضة/لتر (النبضة = %.2f مل)" % (
                cal_k, 1000.0 / cal_k))
    print("-" * 65)
    print("  💡 الإعدادات التي تضبط عليها الماكينة لهذه العبوة:")
    print("     1) لو كنت تشغّل بالتعبئة الزمنية (Time Fill):")
    print("        >> اضبط السرعة = %d%% | اضبط زمن التعبئة = %.2f ثانية" % (cur_spd, total_time_s))
    if total_pulses > 5:
        print("     2) لو كنت تشغّل بحساس التدفق (Flow Sensor):")
        print("        >> اضبط الحجم المطلوب ليقطع بعد: %d نبضة" % total_pulses)
    print("=" * 65)

    # خيار حفظ هذه النتيجة في config.json
    save_ans = input("\n  هل تريد حفظ معدل هذه العبوة في ملف إعدادات الماكينة؟ (y/n): ").strip().lower()
    if save_ans == "y":
        try:
            cfg = {}
            try:
                with open(CFG_FILE, "r") as f:
                    cfg = json.load(f)
            except Exception:
                pass
            
            # تحديث معدل التدفق والنبضات
            if rate_ml_s > 0:
                # معدل الضخ عند 100% سرعة
                spd_factor = max(0.2, cur_spd / 100.0)
                cfg["t_ml_s"] = round(rate_ml_s / spd_factor, 2)
            if cal_k > 0:
                cfg["cal_k"] = round(cal_k, 2)
                
            with open(CFG_FILE, "w") as f:
                json.dump(cfg, f)
            print("  ✅ تم الحفظ بنجاح في %s! أصبحت الماكينة تعرف هذا الزمن وهذه السرعة." % CFG_FILE)
        except Exception as e:
            print("  خطأ في الحفظ:", e)

# ============================================================================
# حلقة تكرار فحص عبوات متعددة
# ============================================================================
def main():
    pump_stop()
    while True:
        gc.collect()
        profile_bottle()
        print("\n" + "-" * 50)
        again = input("  هل تريد تجربة عبوة أخرى؟ (y/n): ").strip().lower()
        if again != "y":
            print("\n  شكراً لك! بالتوفيق في تعبئة إنتاجك.")
            break

if __name__ == "__main__":
    main()
