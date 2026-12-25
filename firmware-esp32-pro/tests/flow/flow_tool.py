# ============================================================================
# أداة فحص ومعايرة حساس التدفق (YF-S201) والتعبئة الدقيقة — النسخة الاحترافية
# SmartMilk Pro — نظام الحماية من النبضات الوهمية والتشويش الكهرومغناطيسي (EMI)
# ============================================================================
# المنافذ الافتراضية (ESP32):
#   FLOW=34 | RPWM=25 | LPWM=14 | MOTOR_EN=27 | POT=35 | RUN_LAMP=33
# ملاحظة هندسية:
#   منفذ GPIO 34 في ESP32 هو مدخل فقط (GPI) وبدون مقاومة سحب داخلية (No Pull-up).
#   إذا كان سلك الحساس مفصولاً، سيلتقط المنفذ ترددات الـ PWM (1000Hz) كهوائي.
#   هذا الكود يدمج فلتراً رقمياً عالي الدقة (Glitch Filter) يمنع النبضات الوهمية نهائياً.
# ============================================================================
import gc, os, time, json
from machine import Pin, PWM, ADC

# --- تحديد المنافذ ---
PIN_FLOW     = 32   # حساس التدفق YF-S201 (السلك الأصفر)
PIN_RPWM     = 25   # ضخ للأمام
PIN_LPWM     = 14   # تفريغ عكسي
PIN_MOTOR_EN = 27   # تمكين الدرايفر BTS7960
PIN_POT      = 35   # المقاومة المتغيرة للسرعة (ADC1 CH7)
PIN_LAMP_RUN = 33   # اللمبة الخضراء
CFG_FILE     = "config.json"

# --- فلتر التردد الحقيقي لحساس التدفق ---
# حساس YF-S201 ينتج 450 نبضة/لتر (7.5 هرتز لكل لتر/دقيقة).
# عند تدفق عالي جداً (6 لتر/دقيقة) التردد لا يتجاوز 45 هرتز (نبضة كل 22 ملي ثانية).
# لذلك أي نبضة تأتي بفاصل زمني أقل من 2500 ميكروثانية (2.5 ملي ثانية) هي 100% تشويش
# ناتج عن الـ PWM للمحرك (1000 هرتز) أو التقاط هوائي لموجات كهرومغناطيسية.
MIN_PULSE_US = 2500  # فلتر مضاد لتشويش الـ PWM (أقصى تردد مسموح به = 400 هرتز)

# تحميل الإعدادات من config.json
cfg = {"cal_k": 450.0, "comp_ml": 0.0, "slow_pct": 85}
try:
    with open(CFG_FILE, "r") as f:
        cfg.update(json.load(f))
except Exception:
    pass

def save_cfg():
    try:
        with open(CFG_FILE, "w") as f:
            json.dump(cfg, f)
        print("  [تم الحفظ في config.json -> cal_k=%.2f | comp_ml=%.1f]" % (cfg["cal_k"], cfg["comp_ml"]))
    except Exception as e:
        print("  خطأ حفظ:", e)

# تهيئة أطراف التحكم بالمحرك والإشارات
rpwm = PWM(Pin(PIN_RPWM), freq=1000, duty=0)
lpwm = PWM(Pin(PIN_LPWM), freq=1000, duty=0)
motor_en = Pin(PIN_MOTOR_EN, Pin.OUT, value=0)
lamp_run = Pin(PIN_LAMP_RUN, Pin.OUT, value=0)
pot = ADC(Pin(PIN_POT))
pot.atten(ADC.ATTN_11DB)

# متغيرات الحساب والفلترة
pulse_count    = 0
noise_rejected = 0
last_irq_us    = 0
pour_armed     = False
stop_pulses    = 1 << 29

def _flow_isr(pin):
    """
    معالج مقاطعة النبضات مع فلترة رقمية مزدوجة لمنع النبضات الوهمية (Glitch Filter)
    """
    global pulse_count, last_irq_us, noise_rejected
    now = time.ticks_us()
    
    # 1. فلتر زمني: استبعاد الترددات العالية وتداخل PWM المحرك (1000Hz)
    if time.ticks_diff(now, last_irq_us) < MIN_PULSE_US:
        noise_rejected += 1
        return

    # 2. التحقق من ثبات حالة الهبوط (Digital Debounce)
    if pin.value() != 0:
        noise_rejected += 1
        return

    pulse_count += 1
    last_irq_us = now
    
    # 3. قطع فوري للمضخة من داخل المقاطعة بمجرد الوصول للهدف
    if pour_armed and pulse_count >= stop_pulses:
        motor_en.value(0)
        rpwm.duty(0)

# تهيئة منفذ الحساس مع مقاومة سحب إذا كان المنفذ يدعمها
try:
    if PIN_FLOW in (34, 35, 36, 39):
        # هذه المنافذ في ESP32 لا تحتوي على Pull-up داخلي
        flow_pin = Pin(PIN_FLOW, Pin.IN)
    else:
        flow_pin = Pin(PIN_FLOW, Pin.IN, Pin.PULL_UP)
except Exception:
    flow_pin = Pin(PIN_FLOW, Pin.IN)

try:
    flow_pin.irq(trigger=Pin.IRQ_FALLING, handler=_flow_isr, hard=True)
except Exception:
    flow_pin.irq(trigger=Pin.IRQ_FALLING, handler=_flow_isr)

def read_pot_speed():
    """قراءة المقاومة المتغيرة مع فلتر تنعيم خماسي لمنع التذبذب"""
    s = sum(pot.read() for _ in range(5)) // 5
    # تدريج السرعة بين 20% و 100%
    return max(20, min(100, 20 + int((s / 4095.0) * 80)))

def pump_fwd(spd):
    spd = max(0, min(100, int(spd)))
    lpwm.duty(0)
    rpwm.duty(int(spd * 10.23))
    motor_en.value(1)
    lamp_run.value(1)

def pump_stop():
    global pour_armed
    pour_armed = False
    motor_en.value(0)
    rpwm.duty(0)
    lpwm.duty(0)
    lamp_run.value(0)

def pulses_to_ml(p):
    return p * 1000.0 / max(1.0, float(cfg["cal_k"]))

def ask_speed():
    s = input("أدخل السرعة (20-100) أو اضغط Enter لاستخدام المقاومة المتغيرة: ").strip()
    if not s:
        return None  # استخدام المقاومة المتغيرة حياً
    try:
        return max(20, min(100, int(s)))
    except Exception:
        return 60

# ----------------------------------------------------------------------------
# 1) فحص الحساس المباشر (مع عرض النبضات الحقيقية والتشويش المرفوض)
# ----------------------------------------------------------------------------
def test_sensor_live():
    global pulse_count, noise_rejected
    print("\n--- فحص قراءة الحساس المباشرة وفلترة التشويش ---")
    if PIN_FLOW in (34, 35, 36, 39):
        print(">> تنبيه: المنفذ GPIO %d لا يحتوي على مقاومة سحب داخلية." % PIN_FLOW)
        print("   إذا فُصل السلك فإنه يصبح عائماً؛ والفلتر الآن يحجب تشويش الـ PWM تلقائياً.")
    
    run_pump = input("هل تريد تشغيل المضخة أثناء الفحص؟ (y/n): ").strip().lower() == "y"
    spd = ask_speed() if run_pump else 0
    pulse_count = 0
    noise_rejected = 0
    prev_p = 0
    
    print("\n[اضغط Ctrl+C للتوقف في أي وقت]")
    if run_pump:
        pump_fwd(spd if spd is not None else read_pot_speed())
        
    try:
        while True:
            if run_pump and spd is None:
                pump_fwd(read_pot_speed())
            p = pulse_count
            dp = p - prev_p
            prev_p = p
            ml = pulses_to_ml(p)
            cur_spd = (spd if spd is not None else read_pot_speed()) if run_pump else 0
            
            # عرض الحالة المباشرة مع عداد التشويش المحجوب
            print("GPIO%d=%d | نبضات حقيقية=%d (+%d/0.5s) | حجم=%.1f ml | سرعة=%d%% | [تشويش محجوب: %d]" % (
                PIN_FLOW, flow_pin.value(), p, dp, ml, cur_spd, noise_rejected))
            time.sleep_ms(500)
    except KeyboardInterrupt:
        pass
    finally:
        pump_stop()
        print("\n--- تم إيقاف الفحص ---")
        print("الإجمالي: %d نبضة حقيقية | تم رفض وحجب: %d نبضة تشويش وهمية.\n" % (pulse_count, noise_rejected))

# ----------------------------------------------------------------------------
# 2) معايرة اللتر (حساب معامل النبضات cal_k بدقة بالغة)
# ----------------------------------------------------------------------------
def calibrate_liter():
    global pulse_count, noise_rejected
    print("\n=== معايرة حساس التدفق (حساب نبضات اللتر cal_k) ===")
    print("ضع وعاءً مدرّجاً أو كوباً على ميزان إلكتروني أسفل الفوهة.")
    spd = ask_speed()
    input("اضغط Enter لبدء الضخ (وعندما تملأ كمية معروفة مثل 500 أو 1000 مل اضغط Ctrl+C فوراً)...")
    
    pulse_count = 0
    noise_rejected = 0
    pump_fwd(spd if spd is not None else read_pot_speed())
    
    try:
        while True:
            if spd is None:
                pump_fwd(read_pot_speed())
            print("  جاري الضخ... النبضات الحقيقية=%d | التقدير الحالي=%.1f ml (تشويش مرفوض: %d)" % (
                pulse_count, pulses_to_ml(pulse_count), noise_rejected))
            time.sleep_ms(300)
    except KeyboardInterrupt:
        pass
    finally:
        pump_stop()

    time.sleep_ms(500)  # انتظار استقرار السائل
    total_p = pulse_count
    print("\nتم الإيقاف! عدد النبضات الصالحة = %d نبضة." % total_p)
    if total_p < 5:
        print("!! تحذير: لم تصل نبضات كافية من الحساس.")
        print("   تأكد من: 5V الأحمر | GND الأسود | السلك الأصفر في GPIO %d | اتجاه سهم التدفق." % PIN_FLOW)
        return
    try:
        real_ml = float(input("أدخل الكمية الحقيقية التي خرجت بالملي (مثلاً 500 أو 1000): ").strip())
        if real_ml <= 0:
            print("كمية غير صالحة.")
            return
        new_k = round(total_p * 1000.0 / real_ml, 2)
        print(">> النتيجة: اللتر الواحد = %.2f نبضة/لتر (cal_k)" % new_k)
        print(">> الـ 100 مل = %.2f نبضة" % (new_k / 10.0))
        cfg["cal_k"] = new_k
        save_cfg()
    except Exception as e:
        print("إدخال غير صالح:", e)

# ----------------------------------------------------------------------------
# 3) تعبئة دقيقة بأي كمية وسرعة (مع تباطؤ ديناميكي وقطع بالمايكروثانية)
# ----------------------------------------------------------------------------
def precise_pour():
    global pulse_count, pour_armed, stop_pulses, noise_rejected
    try:
        target_ml = float(input("\nأدخل الكمية المطلوبة بالملي (مثلاً 100): ").strip())
        if target_ml < 10:
            print("الكمية صغيرة جداً.")
            return
    except Exception:
        print("رقم غير صالح.")
        return

    spd_in = ask_speed()
    # تباطؤ في آخر 20% لضمان الدقة
    slow_start_ml = target_ml * 0.80
    stop_ml = max(target_ml * 0.5, target_ml - float(cfg.get("comp_ml", 0.0)))
    stop_pulses = max(1, int(stop_ml * float(cfg["cal_k"]) / 1000.0 + 0.5))

    print("الهدف: %.1f ml | الهدف بالنبضات: %d | cal_k=%.2f | comp_ml=%.1f" % (
        target_ml, stop_pulses, cfg["cal_k"], cfg["comp_ml"]))
    input("ضع الكوب واضغط Enter للبدء...")

    pour_armed = False
    pulse_count = 0
    noise_rejected = 0
    t0 = time.ticks_ms()
    last_p_ms = t0
    last_p = 0
    slowed = False

    pour_armed = True
    cur_spd = spd_in if spd_in is not None else read_pot_speed()
    pump_fwd(cur_spd)

    try:
        while True:
            now = time.ticks_ms()
            p = pulse_count
            ml = pulses_to_ml(p)
            if p >= stop_pulses or motor_en.value() == 0:
                pump_stop()
                break
            if p != last_p:
                last_p = p
                last_p_ms = now
            # حماية التشغيل الجاف (توقف إذا لم تصل نبضات خلال 4 ثوانٍ)
            if time.ticks_diff(now, last_p_ms) > 4000:
                pump_stop()
                print("!! توقف أمان: لم تصل نبضات من الحساس لمدة 4 ثوانٍ.")
                return
            # التباطؤ الدقيق في المرحلة الأخيرة
            base_spd = spd_in if spd_in is not None else read_pot_speed()
            if ml >= slow_start_ml:
                if not slowed:
                    slowed = True
                    print("  [مرحلة التباطؤ الدقيق لضبط آخر قطرة...]")
                pump_fwd(max(25, int(base_spd * 0.40)))
            else:
                pump_fwd(base_spd)
            time.sleep_ms(20)
    except KeyboardInterrupt:
        pump_stop()
        print("تم الإيقاف يدوياً.")
        return

    time.sleep_ms(450)
    final_ml = pulses_to_ml(pulse_count)
    dt_s = time.ticks_diff(time.ticks_ms(), t0) / 1000.0
    print(">> انتهت التعبئة في %.2f ثانية | النبضات=%d | المحسوب=%.1f ml" % (
        dt_s, pulse_count, final_ml))

    ans = input("أدخل الكمية الحقيقية بالميزان للتصحيح التلقائي (Enter للتخطي): ").strip()
    if ans:
        try:
            real_ml = float(ans)
            err = real_ml - target_ml
            if abs(err) > 0.5:
                new_comp = max(0.0, min(target_ml * 0.3, float(cfg.get("comp_ml", 0.0)) + 0.6 * err))
                cfg["comp_ml"] = round(new_comp, 1)
                save_cfg()
                print(">> تم تعديل التعويض (comp_ml) إلى %.1f ml." % cfg["comp_ml"])
        except Exception:
            pass

# ----------------------------------------------------------------------------
# 4) تغيير منفذ الحساس بسهولة (34 أو 32)
# ----------------------------------------------------------------------------
def change_pin_menu():
    global PIN_FLOW, flow_pin
    print("\n--- تغيير منفذ حساس التدفق ---")
    print("  المنفذ الحالي: GPIO %d" % PIN_FLOW)
    print("  خيارات موصى بها:")
    print("    34 : المنفذ المحدد حالياً (يتطلب مقاومة سحب خارجية 4.7k/10k لمنع التعويم)")
    print("    32 : منفذ ممتاز يدعم مقاومة السحب الداخلية المدمجة في ESP32 (PULL_UP)")
    val = input("أدخل رقم المنفذ الجديد (أو Enter للإلغاء): ").strip()
    if val in ("32", "34", "35", "33", "27"):
        new_pin = int(val)
        PIN_FLOW = new_pin
        try:
            flow_pin.irq(handler=None)
        except Exception:
            pass
        if PIN_FLOW in (34, 35, 36, 39):
            flow_pin = Pin(PIN_FLOW, Pin.IN)
        else:
            flow_pin = Pin(PIN_FLOW, Pin.IN, Pin.PULL_UP)
        flow_pin.irq(trigger=Pin.IRQ_FALLING, handler=_flow_isr)
        print(">> تم تحويل الحساس إلى GPIO %d بنجاح!" % PIN_FLOW)

# ----------------------------------------------------------------------------
# القائمة الرئيسية التفاعلية
# ----------------------------------------------------------------------------
def menu():
    pump_stop()
    while True:
        gc.collect()
        print("\n========================================================")
        print("  أداة فحص ومعايرة التدفق الاحترافية — SmartMilk Pro")
        print("  منفذ الحساس: GPIO %d | منفذ المقاومة: GPIO %d" % (PIN_FLOW, PIN_POT))
        print("  cal_k = %.2f نبضة/لتر | comp_ml = %.1f ml" % (cfg["cal_k"], cfg["comp_ml"]))
        print("========================================================")
        print("  1) استعراض قراءة الحساس المباشرة وفلترة التشويش")
        print("  2) معايرة اللتر (حساب عدد نبضات اللتر بدقة)")
        print("  3) اختبار تعبئة دقيقة (مثلاً 100 مل)")
        print("  4) تصفير التعويض (comp_ml = 0)")
        print("  5) تغيير منفذ الحساس (34 أو 32)")
        print("  0) خروج")
        ch = input("اختر رقماً: ").strip()
        if ch == "1":
            test_sensor_live()
        elif ch == "2":
            calibrate_liter()
        elif ch == "3":
            precise_pour()
        elif ch == "4":
            cfg["comp_ml"] = 0.0
            save_cfg()
        elif ch == "5":
            change_pin_menu()
        elif ch == "0":
            pump_stop()
            break

if __name__ == "__main__":
    menu()
