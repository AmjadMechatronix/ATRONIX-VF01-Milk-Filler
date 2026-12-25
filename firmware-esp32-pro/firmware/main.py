# ATRONIX VF-01 Pro (SmartMilk) — Boot Entry & Memory/Rollback Guard
import gc
import time
gc.threshold(4096)
import network
import machine

# أول ما يُنفَّذ: إسكات خطوط المضخة. أرجل ESP32 عالية المقاومة حتى أول
# إسناد، و GPIO14 تُصدر نبضة عند الإقلاع بحكم كونها MTMS، فتبقى نافذة
# تستطيع فيها المضخة أن ترفس. تثبيتها هنا — قبل الشاشة والواي فاي واستيراد
# أي شيء — يقصّر النافذة إلى ما قبل تنفيذ أول سطر بايثون.
# لا يُلغي الحاجة إلى 10k شد سفلي على كل من 27 و25 و14: إقلاع ROM وتحميل
# MicroPython يسبقان هذا السطر ولا سيطرة لنا عليهما.
try:
    from machine import Pin
    import pins
    Pin(pins.MOTOR_EN, Pin.OUT, value=0)   # EN=0 يعطّل نصفي الجسر معًا
    Pin(pins.RPWM, Pin.OUT, value=0)
    Pin(pins.LPWM, Pin.OUT, value=0)
    Pin(pins.LAMP_RUN, Pin.OUT, value=pins.LAMP_OFF)   # ولا تُضيء قبل أن يبدأ شيء
    Pin(pins.LAMP_ALM, Pin.OUT, value=pins.LAMP_OFF)
except Exception as e:
    print("pump safe-state:", e)

# ثم أطراف الشاشة: منع تشويش الإقلاع البارد قبل تشغيل الواي فاي
try:
    from machine import Pin
    import pins
    Pin(pins.TFT_CS, Pin.OUT, value=1)    # CS HIGH
    Pin(pins.TFT_DC, Pin.OUT, value=0)    # DC LOW
    Pin(pins.TFT_RST, Pin.OUT, value=0)   # RST LOW حتى استقرار التغذية والواي فاي
    time.sleep_ms(100)
except Exception:
    pass

# سجل الإقلاع على الفلاش. على تغذية 12V لا يوجد منفذ تسلسلي، فلا طريقة
# لرؤية سبب إعادة التشغيل. هذا السجل يبقى بعد انقطاع الكهرباء، فيُقرأ
# لاحقًا عبر USB بـ:  print(open("boot.log").read())
# السطر "b <سبب> <ذاكرة>" يُكتب عند الإقلاع، و"k" يُكتب بعد أن تصل
# اللوحة إلى حلقة التشغيل. سطر b بلا k بعده = انهيار قبل التشغيل، وهذه
# بصمة انهيار الجهد: أسطر b متتالية بلا k واحد.
BOOT_LOG = "boot.log"
MAX_LOG = 2000          # بايت. يُقلَّم إلى النصف عند التجاوز.


def _jot(line):
    try:
        import os
        try:
            if os.stat(BOOT_LOG)[6] > MAX_LOG:
                with open(BOOT_LOG, "r") as f:
                    keep = f.read()[-MAX_LOG // 2:]
                with open(BOOT_LOG, "w") as f:
                    f.write(keep[keep.find(chr(10)) + 1:])
        except OSError:
            pass
        with open(BOOT_LOG, "a") as f:
            f.write(line + chr(10))
    except Exception:
        pass


try:
    gc.collect()
    _jot("b %d %d" % (machine.reset_cause(), gc.mem_free()))
except Exception:
    pass

def _wifi_first():
    try:
        ap = network.WLAN(network.AP_IF)
        if not ap.active():
            ap.active(True)
        return True
    except Exception as e:
        print("wifi first:", e)
        return False

_ok = _wifi_first()
try:
    _rtc = machine.RTC()
    _tries = _rtc.memory()
    _tries = _tries[0] if _tries else 0
    if not _ok and _tries < 2:
        _rtc.memory(bytes([_tries + 1]))
        print("wifi failed -> hard reset", _tries + 1)
        machine.reset()
    _rtc.memory(b"\x00")
except Exception as e:
    print("rtc:", e)

_spi = None
try:
    from machine import SPI, Pin
    import pins
    _spi = SPI(pins.SPI_ID, baudrate=pins.SPI_BAUD, polarity=0, phase=0,
               sck=Pin(pins.TFT_SCK), mosi=Pin(pins.TFT_MOSI), miso=Pin(pins.TFT_MISO))
except Exception as e:
    print("spi first:", e)

def _clean_tmp():
    import os
    try:
        for fn in os.listdir():
            if fn.endswith(".up"):
                try:
                    os.remove(fn)
                except OSError:
                    pass
    except Exception:
        pass

def _rollback():
    import os
    try:
        names = [n.strip() for n in open("upd.txt").read().split(chr(10)) if n.strip()]
    except OSError:
        return False
    done = False
    for n in names:
        try:
            os.stat(n + ".bak")
            try:
                os.remove(n)
            except OSError:
                pass
            os.rename(n + ".bak", n)
            print("rollback:", n)
            done = True
        except OSError:
            pass
    try:
        os.remove("upd.txt")
    except OSError:
        pass
    return done

_clean_tmp()
gc.collect()
try:
    import app_core
    gc.collect()
    app_core.boot(_spi)
    try:
        machine.RTC().memory(b"\x00")
    except Exception:
        pass
    gc.collect()
except Exception as _e:
    print("BOOT FAILED:", _e)
    if _rollback():
        machine.reset()
    try:
        _r = machine.RTC()
        _m = _r.memory()
        _n = _m[0] if _m else 0
        if _n < 3:
            _r.memory(bytes([_n + 1]))
            time.sleep_ms(400)
            machine.reset()
    except Exception:
        pass
    raise
gc.collect()
gc.threshold(max(4096, min(12288, gc.mem_free() // 3)))
print("gc threshold", gc.threshold(), "py free", gc.mem_free())
_jot("k")        # وصلنا الحلقة: الإقلاع تمّ سليمًا
app_core.run()
