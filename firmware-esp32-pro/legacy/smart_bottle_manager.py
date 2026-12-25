# ============================================================================
# نظام إدارة ومعايرة وتعبئة العبوات الذكي — SmartBottle Manager
# ----------------------------------------------------------------------------
# المميزات:
#   1. معايرة أي عبوة (تشغيل المضخة ثم إيقافها عند الامتلاء بضغطة Enter).
#   2. طباعة ملخص صريح للسرعة والزمن والنبضات لتسجلها عندك.
#   3. حفظ العبوة تلقائياً في قائمة العبوات المحفوظة (saved_bottles.json).
#   4. ظهور العبوة المحفوظة فوراً في القائمة الرئيسية لتعبئتها والتأكد منها بضغطة زر!
# ============================================================================
import gc, os, time, json, sys
from machine import Pin, PWM, ADC

try:
    import uselect
    spoll = uselect.poll()
    spoll.register(sys.stdin, uselect.POLLIN)
except Exception:
    spoll = None

# المنافذ المعتمدة (ESP32)
PIN_FLOW     = 32   # حساس التدفق YF-S201
PIN_RPWM     = 25   # ضخ للأمام
PIN_LPWM     = 14   # تفريغ عكسي
PIN_MOTOR_EN = 27   # تفعيل الدرايفر BTS7960
PIN_POT      = 35   # المقاومة المتغيرة للسرعة
PIN_LAMP_RUN = 33   # اللمبة الخضراء
DB_FILE      = "saved_bottles.json"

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
    if time.ticks_diff(now, last_irq_us) < MIN_PULSE_US: return
    if pin.value() != 0: return
    pulse_count += 1
    last_irq_us = now

flow_pin = Pin(PIN_FLOW, Pin.IN, Pin.PULL_UP)
try: flow_pin.irq(trigger=Pin.IRQ_FALLING, handler=_flow_isr, hard=True)
except: flow_pin.irq(trigger=Pin.IRQ_FALLING, handler=_flow_isr)

def read_pot_speed():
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

def check_key():
    if spoll:
        try:
            if spoll.poll(0):
                sys.stdin.read(1)
                return True
        except: pass
    return False

def flush_keys():
    if spoll:
        try:
            while spoll.poll(0): sys.stdin.read(1)
        except: pass

def load_bottles():
    """تحميل قائمة العبوات المحفوظة"""
    try:
        with open(DB_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return []

def save_bottles(bottles):
    """حفظ قائمة العبوات في ملف JSON على الفلاش"""
    try:
        with open(DB_FILE, "w") as f:
            json.dump(bottles, f)
        return True
    except Exception as e:
        print("خطأ في حفظ العبوات:", e)
        return False

# ============================================================================
# 1) تدريب ومعايرة عبوة جديدة (ضخ ثم إيقاف وحساب الزمن والسرعة)
# ============================================================================
def train_new_bottle():
    global pulse_count
    print("\n" + "=" * 65)
    print("      🎯 تدريب ومعايرة عبوة جديدة وحفظها في النظام")
    print("=" * 65)
    
    name = input("  1. أدخل سعة أو اسم العبوة (مثلاً: 500 مل أو قارورة صغيرة): ").strip()
    if not name: name = "عبوة جديدة"
    
    print("\n  💡 السرعة المقترحة للحليب هي 60% (لمنع الرغوة والتناثر)")
    s_in = input("  2. اضغط Enter لاعتماد 60% (أو اكتب سرعة أخرى 20-100): ").strip()
    try: chosen_spd = max(20, min(100, int(s_in)))
    except: chosen_spd = 60

    print("\n  >> طريقة الاختبار:")
    print("     - ضع العبوة [%s] فارغة تحت الفوهة." % name)
    print("     - اضغط Enter لبدء التعبئة.")
    print("     - بمجرد وصول السائل للعلامة اضغط Enter فوراً للإيقاف!")
    print("-" * 65)
    
    flush_keys()
    input("  اضغط Enter الآن لبدء الضخ... ")
    flush_keys()

    pulse_count = 0
    t0 = time.ticks_ms()
    t_stopped_ms = 0
    pump_fwd(chosen_spd)

    print("\n  [🟢 المضخة تضخ الحليب الآن بسرعة %d%%...] راقب المستوى واضغط Enter للإيقاف!\n" % chosen_spd)

    try:
        while True:
            if check_key():
                pump_stop()
                t_stopped_ms = time.ticks_diff(time.ticks_ms(), t0)
                break
            now = time.ticks_ms()
            elapsed_s = time.ticks_diff(now, t0) / 1000.0
            print("  ⏱️ جاري الضخ... الوقت = %5.2f ثانية | النبضات = %4d" % (
                elapsed_s, pulse_count), end="\r")
            time.sleep_ms(30)
    except KeyboardInterrupt:
        pump_stop()
        t_stopped_ms = time.ticks_diff(time.ticks_ms(), t0)
    finally:
        pump_stop()

    exact_time_s = max(0.1, t_stopped_ms / 1000.0)
    exact_ms = int(t_stopped_ms)
    exact_pulses = pulse_count

    vol_num = 0.0
    try:
        vol_num = float(''.join(c for c in name if c.isdigit() or c == '.'))
    except: pass
    rate_ml_s = (vol_num / exact_time_s) if vol_num > 0 else 0.0

    # طباعة ملخص صريح يسجله المستخدم عنده
    print("\n\n" + "=" * 65)
    print("        📋 ملخص إعداد العبوة: [ %s ]" % name)
    print("=" * 65)
    print("  ⭐ الأرقام المطلوب تسجيلها وضبط الماكينة عليها:")
    print("  -------------------------------------------------------------")
    print("  ⚡ السرعة المعتمدة (Speed):       %d%%" % chosen_spd)
    print("  ⏱️ الزمن الفعلي الدقيق (Time):     %.2f ثانية (بالضبط %d ms)" % (exact_time_s, exact_ms))
    print("  🌊 عدد نبضات الحساس (Pulses):     %d نبضة" % exact_pulses)
    if rate_ml_s > 0:
        print("  🚀 معدل التدفق الفعلي:           %.2f مل في الثانية" % rate_ml_s)
    print("  -------------------------------------------------------------")
    print("  💡 للبرمجة في الماكينة: اضبط [السرعة = %d%%] و [الزمن = %.2f ثانية]" % (
        chosen_spd, exact_time_s))
    print("=" * 65)

    # حفظ العبوة في القائمة
    bottles = load_bottles()
    # تحديث العبوة إذا كانت موجودة بنفس الاسم أو إضافتها
    updated = False
    new_entry = {
        "name": name,
        "spd": chosen_spd,
        "time_s": round(exact_time_s, 2),
        "time_ms": exact_ms,
        "pulses": exact_pulses,
        "vol": vol_num
    }
    for i, b in enumerate(bottles):
        if b.get("name") == name:
            bottles[i] = new_entry
            updated = True
            break
    if not updated:
        bottles.append(new_entry)

    save_bottles(bottles)
    print("  💾 تم حفظ العبوة [%s] بنجاح! ستظهر لك الآن في القائمة الرئيسية للتعبئة المباشرة." % name)
    input("\n  اضغط Enter للعودة للواجهة الرئيسية... ")

# ============================================================================
# 2) تعبئة عبوة محفوظة مسبقاً للتأكد التام
# ============================================================================
def fill_saved_bottle(b):
    global pulse_count
    name = b.get("name", "عبوة")
    spd = b.get("spd", 60)
    dur_s = b.get("time_s", 10.0)
    dur_ms = b.get("time_ms", int(dur_s * 1000))
    pulses = b.get("pulses", 0)

    print("\n" + "=" * 65)
    print("      🥛 تعبئة تلقائية للتأكد: [ %s ]" % name)
    print("      الإعدادات المحفوظة: سرعة = %d%% | زمن = %.2f ثانية | نبضات = %d" % (
        spd, dur_s, pulses))
    print("=" * 65)
    print("  - ضع القارورة الفارغة تحت الفوهة.")
    print("  - ستقوم المضخة بالضخ بدقة وتفصل تلقائياً عند %.2f ثانية بالضبط!" % dur_s)
    
    flush_keys()
    input("  اضغط Enter للبدء بالتعبئة... ")
    flush_keys()

    t_stopped_ms = 0
    t0 = time.ticks_ms()
    pump_fwd(spd)

    print("\n  [🟢 المضخة تضخ الآن...] انتظر حتى تفصل تلقائياً عند تمام الوقت.\n")

    try:
        while True:
            now = time.ticks_ms()
            elapsed_ms = time.ticks_diff(now, t0)
            
            # الفصل الفوري الدقيق عند بلوغ الزمن بالملي ثانية
            if elapsed_ms >= dur_ms:
                pump_stop()
                t_stopped_ms = elapsed_ms
                break
                
            rem_ms = dur_ms - elapsed_ms
            if rem_ms > 80:
                print("  ⏱️ التعبئة: %5.2f / %.2f ثانية | النبضات: %4d" % (
                    elapsed_ms / 1000.0, dur_s, pulse_count), end="\r")
                time.sleep_ms(25)
            else:
                # آخر 80 ملي ثانية: مراقبة فائقة السرعة بدون تأخير للقطع الدقيق
                time.sleep_us(500)
    except KeyboardInterrupt:
        pump_stop()
        t_stopped_ms = time.ticks_diff(time.ticks_ms(), t0)
        print("\n  تم الإيقاف يدوياً.")
        return
    finally:
        pump_stop()

    time.sleep_ms(150)
    final_s = t_stopped_ms / 1000.0
    print("\n\n" + "=" * 50)
    print("  ✅ اكتملت التعبئة التلقائية وفصلت المضخة بالضبط!")
    print("  - الزمن المحدد: %.2f ثانية (%d ms)" % (dur_s, dur_ms))
    print("  - الزمن الفعلي : %.2f ثانية (%d ms)" % (final_s, t_stopped_ms))
    print("  - النبضات المسجلة: %d نبضة" % pulse_count)
    print("=" * 50)
    print("  انظر إلى القارورة الآن للتأكد من وصول الحليب للعلامة المطلوبة.")
    input("\n  اضغط Enter للعودة للقائمة الرئيسية... ")

# ============================================================================
# الواجهة الأولية والقائمة الرئيسية
# ============================================================================
def main_menu():
    pump_stop()
    while True:
        gc.collect()
        bottles = load_bottles()
        
        print("\n" + "=" * 68)
        print("     🥛 نظام إدارة ومعايرة وتعبئة العبوات — SmartMilk")
        print("=" * 68)
        print("  [1] معايرة عبوة جديدة (ضخ يدوي ثم إيقاف لحساب وحفظ السرعة والزمن)")
        
        if bottles:
            print("\n  --- العبوات المحفوظة (اضغط الرقم للتعبئة والتأكد فوراً): ---")
            for idx, b in enumerate(bottles, start=2):
                print("  [%d] تعبئة: %-12s (سرعة: %2d%% | زمن: %5.2fs | نبضات: %4d)" % (
                    idx, b.get("name"), b.get("spd", 60), b.get("time_s", 0), b.get("pulses", 0)))
            print("  [D] حذف عبوة من القائمة")
            
        print("  [0] خروج")
        print("=" * 68)
        
        choice = input("  اختر رقم الخيار: ").strip()
        
        if choice == "1":
            train_new_bottle()
        elif choice == "0":
            pump_stop()
            print("  في أمان الله!")
            break
        elif choice.lower() == "d" and bottles:
            d_idx = input("  أدخل رقم العبوة التي تريد حذفها (مثلاً 2): ").strip()
            try:
                num = int(d_idx)
                if 2 <= num < len(bottles) + 2:
                    del_name = bottles[num - 2].get("name")
                    del bottles[num - 2]
                    save_bottles(bottles)
                    print("  تم حذف العبوة [%s] بنجاح." % del_name)
            except: pass
        else:
            try:
                num = int(choice)
                if 2 <= num < len(bottles) + 2:
                    fill_saved_bottle(bottles[num - 2])
            except:
                pass

if __name__ == "__main__":
    main_menu()
