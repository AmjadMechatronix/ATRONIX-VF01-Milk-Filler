# ============================================================================
# أداة المعايرة والضبط الشاملة لنظام التعبئة الذكي (SmartMilk Calibration Master)
# تدعم: فحص السرعة، قياس الزمن، عد النبضات، وضبط الحجم بالملي بالضبط
# المنافذ الفيزيائية المعتمدة (ESP32):
#   FLOW=32 (مع سحب داخلي) | RPWM=25 | LPWM=14 | EN=27 | POT=35 | LAMP=33
# ============================================================================
import gc, os, time, json
from machine import Pin, PWM, ADC

# --- تعريف المنافذ ---
PIN_FLOW     = 32   # حساس التدفق YF-S201 (السلك الأصفر)
PIN_RPWM     = 25   # ضخ للأمام (Forward)
PIN_LPWM     = 14   # سحب عكسي (Reverse / Suction)
PIN_MOTOR_EN = 27   # تفعيل الدرايفر BTS7960
PIN_POT      = 35   # المقاومة المتغيرة للسرعة (ADC1 CH7)
PIN_LAMP_RUN = 33   # لمبة التشغيل الخضراء
CFG_FILE     = "config.json"

# فلتر لمنع التشويش الكهربائي (أقصى تردد 500 هرتز)
MIN_PULSE_US = 2000  

# الإعدادات الافتراضية
cfg = {
    "cal_k": 450.0,       # عدد نبضات اللتر الواحد
    "t_ml_s": 35.0,       # معدل الضخ الزمني (ملي في الثانية عند 100% سرعة)
    "comp_ml": 2.0,       # تعويض القصور الذاتي (ملي يقطعها مبكراً لمنع الزيادة)
    "slow_pct": 85,       # نسبة بدء التباطؤ (مثلاً عند 85% من الكمية المطلوبة)
    "slow_spd": 25        # سرعة التباطؤ لضبط آخر قطرة
}

# تحميل الإعدادات الحالية من الجهاز
try:
    with open(CFG_FILE, "r") as f:
        cfg.update(json.load(f))
except Exception:
    pass

def save_cfg():
    """حفظ الإعدادات المحدثة في ملف config.json المعتمد للنظام بالكامل"""
    try:
        with open(CFG_FILE, "w") as f:
            json.dump(cfg, f)
        print("  [تم حفظ المعايرة بنجاح -> cal_k=%.2f | t_ml_s=%.2f | comp=%.1f ml]" % (
            cfg["cal_k"], cfg["t_ml_s"], cfg["comp_ml"]))
    except Exception as e:
        print("  خطأ في حفظ الإعدادات:", e)

# تهيئة المحرك واللمبة ومقاومة السرعة
rpwm = PWM(Pin(PIN_RPWM), freq=1000, duty=0)
lpwm = PWM(Pin(PIN_LPWM), freq=1000, duty=0)
motor_en = Pin(PIN_MOTOR_EN, Pin.OUT, value=0)
lamp_run = Pin(PIN_LAMP_RUN, Pin.OUT, value=0)
pot = ADC(Pin(PIN_POT))
pot.atten(ADC.ATTN_11DB)

# متغيرات المقاطعة والتحكم
pulse_count = 0
last_irq_us = 0
pour_armed  = False
stop_pulses = 1 << 29

def _flow_isr(pin):
    """معالج المقاطعة السريع للحساس مع قطع فوري عند الوصول للهدف"""
    global pulse_count, last_irq_us
    now = time.ticks_us()
    if time.ticks_diff(now, last_irq_us) < MIN_PULSE_US:
        return
    if pin.value() != 0:
        return
    pulse_count += 1
    last_irq_us = now
    
    # فصل فوري من داخل الهاردوير بمجرد بلوغ النبضة المستهدفة
    if pour_armed and pulse_count >= stop_pulses:
        motor_en.value(0)
        rpwm.duty(0)

# تهيئة منفذ الحساس مع مقاومة السحب الداخلية
flow_pin = Pin(PIN_FLOW, Pin.IN, Pin.PULL_UP)
try:
    flow_pin.irq(trigger=Pin.IRQ_FALLING, handler=_flow_isr, hard=True)
except Exception:
    flow_pin.irq(trigger=Pin.IRQ_FALLING, handler=_flow_isr)

def read_pot_speed():
    """قراءة المقاومة المتغيرة مع فلتر تنعيم خماسي لمنع التذبذب"""
    s = sum(pot.read() for _ in range(5)) // 5
    # السرعة من 20% كحد أدنى إلى 100%
    return max(20, min(100, 20 + int((s / 4095.0) * 80)))

def pump_fwd(spd):
    """تشغيل المضخة للأمام بسرعة معينة (نسبة مئوية)"""
    spd = max(0, min(100, int(spd)))
    lpwm.duty(0)
    rpwm.duty(int(spd * 10.23))
    motor_en.value(1)
    lamp_run.value(1)

def pump_rev(spd=40):
    """سحب عكسي لتفريغ الخرطوم ومنع التنقيط"""
    spd = max(0, min(100, int(spd)))
    rpwm.duty(0)
    lpwm.duty(int(spd * 10.23))
    motor_en.value(1)
    lamp_run.value(1)

def pump_stop():
    """إيقاف فوري وتام للمضخة مع كبح كهربائي"""
    global pour_armed
    pour_armed = False
    motor_en.value(0)
    rpwm.duty(0)
    lpwm.duty(0)
    lamp_run.value(0)

def pulses_to_ml(p):
    """تحويل عدد النبضات إلى مل بناءً على معامل المعايرة"""
    return p * 1000.0 / max(1.0, float(cfg["cal_k"]))

def ask_speed():
    """سؤال المستخدم عن السرعة أو استخدام المقاومة المتغيرة"""
    s = input("  حدد السرعة المطلوبة (20-100) أو اضغط Enter لاستخدام المقاومة المتغيرة: ").strip()
    if not s:
        return None  # استخدام المقاومة المتغيرة حياً
    try:
        return max(20, min(100, int(s)))
    except Exception:
        return 60

# ============================================================================
# 1) معايرة الحجم الحقيقي (حساب cal_k بالملي بدقة جراحية)
# ============================================================================
def calibrate_volume():
    global pulse_count
    print("\n" + "=" * 60)
    print("  [1] معايرة النبضات مقابل الحجم الفعلي بالملي")
    print("=" * 60)
    print("  ضع قارورة فارغة (مثلاً 500 مل أو 1000 مل) تحت الفوهة.")
    spd = ask_speed()
    
    input("  اضغط Enter للبدء... (وعند وصول السائل لخط العلامة اضغط Ctrl+C فوراً): ")
    pulse_count = 0
    t0 = time.ticks_ms()
    pump_fwd(spd if spd is not None else read_pot_speed())
    
    try:
        while True:
            cur_s = spd if spd is not None else read_pot_speed()
            if spd is None:
                pump_fwd(cur_s)
            elapsed_s = time.ticks_diff(time.ticks_ms(), t0) / 1000.0
            p = pulse_count
            print("  جاري الضخ... الوقت=%.1f ثانية | النبضات=%d | السرعة=%d%%" % (elapsed_s, p, cur_s))
            time.sleep_ms(300)
    except KeyboardInterrupt:
        pass
    finally:
        pump_stop()

    time.sleep_ms(400)
    total_time_s = max(0.1, time.ticks_diff(time.ticks_ms(), t0) / 1000.0)
    total_p = pulse_count
    
    print("\n  >> تم الإيقاف! البيانات المسجلة:")
    print("     - عدد النبضات المقروءة: %d نبضة" % total_p)
    print("     - الزمن المستغرق: %.2f ثانية" % total_time_s)
    
    if total_p < 5:
        print("  !! تنبيه: لم تصل نبضات كافية لمعايرة الحساس.")
        return

    ans = input("\n  أدخل الكمية الحقيقية التي امتلأت بالملي (مثلاً 500): ").strip()
    try:
        real_ml = float(ans)
        if real_ml <= 0:
            return
        
        # 1. حساب معامل النبضات الجديد للتر الواحد (cal_k)
        new_k = round((total_p * 1000.0) / real_ml, 2)
        
        # 2. حساب معدل الضخ بالزمن (ملي في الثانية عند 100% سرعة)
        actual_spd_pct = (spd if spd is not None else read_pot_speed()) / 100.0
        ml_per_sec_100 = round((real_ml / total_time_s) / max(0.2, actual_spd_pct), 2)
        
        print("\n" + "-" * 50)
        print("  نتيجة المعايرة الدقيقة:")
        print("  >> معامل النبضات الجديد (cal_k) = %.2f نبضة/لتر" % new_k)
        print("  >> النبضة الواحدة = %.3f مل" % (1000.0 / new_k))
        print("  >> معدل الضخ الزمني (t_ml_s)  = %.2f مل/ثانية" % ml_per_sec_100)
        print("-" * 50)
        
        cfg["cal_k"] = new_k
        cfg["t_ml_s"] = ml_per_sec_100
        save_cfg()
    except Exception as e:
        print("  إدخال غير صالح:", e)

# ============================================================================
# 2) تجربة تعبئة دقيقة بالملي (مع تباطؤ ذكي وتعويض القصور الذاتي)
# ============================================================================
def test_precise_fill():
    global pulse_count, pour_armed, stop_pulses
    print("\n" + "=" * 60)
    print("  [2] تجربة تعبئة دقيقة بالملي (100، 250، 500 مل...)")
    print("=" * 60)
    
    vol_str = input("  أدخل الحجم المطلوب بالملي (مثلاً 100 أو 500): ").strip()
    try:
        target_ml = float(vol_str)
        if target_ml < 10:
            print("  الحجم صغير جداً.")
            return
    except Exception:
        print("  رقم غير صالح.")
        return

    spd_in = ask_speed()
    
    # حساب نقطة بدء التباطؤ (مثلاً عند 85% من الحجم)
    slow_pct = float(cfg.get("slow_pct", 85)) / 100.0
    slow_start_ml = target_ml * slow_pct
    
    # حساب نقطة الفصل مع تعويض القصور الذاتي (comp_ml)
    comp_ml = float(cfg.get("comp_ml", 0.0))
    stop_ml = max(target_ml * 0.5, target_ml - comp_ml)
    stop_pulses = max(1, int(stop_ml * float(cfg["cal_k"]) / 1000.0 + 0.5))

    print("\n  الهدف: %.1f ml | نبضات القطع: %d | تعويض القصور: %.1f ml" % (
        target_ml, stop_pulses, comp_ml))
    input("  ضع القارورة واضغط Enter لبدء التعبئة: ")

    pour_armed = False
    pulse_count = 0
    t0 = time.ticks_ms()
    last_p = 0
    last_p_time = t0
    slowed = False

    pour_armed = True
    base_spd = spd_in if spd_in is not None else read_pot_speed()
    pump_fwd(base_spd)

    try:
        while True:
            now = time.ticks_ms()
            p = pulse_count
            ml = pulses_to_ml(p)
            
            # شرط الإيقاف الفوري
            if p >= stop_pulses or motor_en.value() == 0:
                pump_stop()
                break
                
            if p != last_p:
                last_p = p
                last_p_time = now
                
            # حماية التشغيل الجاف
            if time.ticks_diff(now, last_p_time) > 4000:
                pump_stop()
                print("  !! توقف أمان: انقطاع النبضات لمدة 4 ثوانٍ.")
                return

            # التباطؤ الذكي لضبط آخر قطرة بالملي
            cur_s = spd_in if spd_in is not None else read_pot_speed()
            if ml >= slow_start_ml:
                if not slowed:
                    slowed = True
                    print("  >> [مرحلة التهدئة الدقيقة...] سرعة 25%")
                pump_fwd(max(20, int(cfg.get("slow_spd", 25))))
            else:
                pump_fwd(cur_s)
                
            time.sleep_ms(15)
    except KeyboardInterrupt:
        pump_stop()
        print("\n  تم الإيقاف يدوياً.")
        return

    time.sleep_ms(450)  # انتظار استقرار آخر قطرة
    final_ml = pulses_to_ml(pulse_count)
    dt_s = time.ticks_diff(time.ticks_ms(), t0) / 1000.0
    
    print("\n  " + "=" * 45)
    print("  انتهت التعبئة في: %.2f ثانية" % dt_s)
    print("  النبضات المسجلة: %d نبضة" % pulse_count)
    print("  الحجم المقاس بالحساس: %.1f مل" % final_ml)
    print("  " + "=" * 45)

    ans = input("\n  أدخل الكمية الفعلية بالميزان/المخبار لضبط التعويض التلقائي (Enter للتخطي): ").strip()
    if ans:
        try:
            real_ml = float(ans)
            err = real_ml - target_ml
            print("  الفرق: %+.1f مل" % err)
            if abs(err) >= 0.5:
                # تعديل تعويض القصور الذاتي تلقائياً
                old_comp = float(cfg.get("comp_ml", 0.0))
                new_comp = max(0.0, min(target_ml * 0.25, old_comp + (0.5 * err)))
                cfg["comp_ml"] = round(new_comp, 1)
                save_cfg()
                print("  >> تم تحديث تعويض القطع إلى: %.1f مل (جرّب التعبئة مرة ثانية وستكون مضبوطة 100%%)." % cfg["comp_ml"])
        except Exception:
            pass

# ============================================================================
# 3) اختبار الضخ الزمني (قياس كمية الضخ بالثواني والسرعة)
# ============================================================================
def test_time_pump():
    global pulse_count
    print("\n" + "=" * 60)
    print("  [3] اختبار الضخ بالزمن الثابت (لمعايرة مل/ثانية)")
    print("=" * 60)
    sec_str = input("  حدد مدة الضخ بالثواني (مثلاً 5 أو 10): ").strip()
    try:
        dur_s = float(sec_str)
        if dur_s <= 0: return
    except Exception: return

    spd = ask_speed()
    input("  اضغط Enter للبدء بالضخ لمدة %.1f ثانية: " % dur_s)
    
    pulse_count = 0
    t0 = time.ticks_ms()
    cur_spd = spd if spd is not None else read_pot_speed()
    pump_fwd(cur_spd)

    try:
        while True:
            elapsed = time.ticks_diff(time.ticks_ms(), t0) / 1000.0
            if elapsed >= dur_s:
                break
            time.sleep_ms(50)
    except KeyboardInterrupt:
        pass
    finally:
        pump_stop()

    print("\n  تم انتهاء الضخ الزمني!")
    print("  - الزمن الفعلي: %.2f ثانية" % dur_s)
    print("  - نبضات الحساس: %d نبضة (تعادل تقريباً %.1f مل)" % (
        pulse_count, pulses_to_ml(pulse_count)))
    
    ans = input("  أدخل الكمية التي خرجت بالملي لحساب معدل الضخ (Enter للتخطي): ").strip()
    if ans:
        try:
            out_ml = float(ans)
            rate = round(out_ml / dur_s, 2)
            print("  >> معدل الضخ الفعلي = %.2f مل/ثانية عند سرعة %d%%" % (rate, cur_spd))
            actual_spd_pct = cur_spd / 100.0
            cfg["t_ml_s"] = round(rate / max(0.2, actual_spd_pct), 2)
            save_cfg()
        except Exception:
            pass

# ============================================================================
# 4) تشغيل يدوي حر مع قراءة حية لجميع المتغيرات
# ============================================================================
def test_manual_live():
    global pulse_count
    print("\n--- تشغيل يدوي حر (تحكم بالسرعة من المقاومة مباشرة) ---")
    print("اضغط Ctrl+C للإيقاف في أي وقت...")
    pulse_count = 0
    t0 = time.ticks_ms()
    prev_p = 0
    pump_fwd(read_pot_speed())

    try:
        while True:
            cur_spd = read_pot_speed()
            pump_fwd(cur_spd)
            p = pulse_count
            dp = p - prev_p
            prev_p = p
            ml = pulses_to_ml(p)
            dt_s = time.ticks_diff(time.ticks_ms(), t0) / 1000.0
            print("الزمن=%.1fs | سرعة=%3d%% | نبضات=%4d (+%2d/0.5s) | الحجم=%.1f ml" % (
                dt_s, cur_spd, p, dp, ml))
            time.sleep_ms(500)
    except KeyboardInterrupt:
        pass
    finally:
        pump_stop()
        print("\nتم إيقاف التشغيل اليدوي.")

# ============================================================================
# 5) سحب عكسي (تفريغ الخرطوم لمنع التنقيط)
# ============================================================================
def run_reverse_suction():
    sec_str = input("أدخل مدة السحب العكسي بالثواني (مثلاً 1.5): ").strip()
    try:
        dur = float(sec_str)
        if dur <= 0: return
    except Exception: return
    
    print("جاري السحب العكسي...")
    pump_rev(50)
    time.sleep(dur)
    pump_stop()
    print("تم إيقاف السحب العكسي.")

# ============================================================================
# القائمة الرئيسية التفاعلية
# ============================================================================
def menu():
    pump_stop()
    while True:
        gc.collect()
        print("\n" + "=" * 62)
        print("     نظام المعايرة والضبط الذكي — SmartMilk Master")
        print("     الحساس: GPIO 32 | المقاومة: GPIO 35 | المضخة: GPIO 25")
        print("     cal_k = %.2f نبضة/لتر | comp = %.1f ml | t_ml_s = %.1f" % (
            cfg["cal_k"], cfg["comp_ml"], cfg["t_ml_s"]))
        print("=" * 62)
        print("  1) معايرة الحجم الحقيقي (ملء قارورة 500 أو 1000 مل وحساب cal_k)")
        print("  2) تجربة تعبئة دقيقة بالملي (مثلاً 100 مل مع التباطؤ والتعويض)")
        print("  3) اختبار الضخ بالزمن الثابت (لمعايرة ثواني الضخ مل/ثانية)")
        print("  4) تشغيل يدوي حر مع قراءة فورية للسرعة والنبضات والملي")
        print("  5) سحب عكسي (تفريغ الأنبوب لمنع التنقيط)")
        print("  6) تصفير تعويض القصور الذاتي (comp_ml = 0)")
        print("  0) خروج")
        ch = input("اختر رقم الخيار: ").strip()
        
        if ch == "1":
            calibrate_volume()
        elif ch == "2":
            test_precise_fill()
        elif ch == "3":
            test_time_pump()
        elif ch == "4":
            test_manual_live()
        elif ch == "5":
            run_reverse_suction()
        elif ch == "6":
            cfg["comp_ml"] = 0.0
            save_cfg()
        elif ch == "0":
            pump_stop()
            print("مع السلامة!")
            break

if __name__ == "__main__":
    menu()
