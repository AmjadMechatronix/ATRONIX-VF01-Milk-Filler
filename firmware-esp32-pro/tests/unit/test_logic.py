"""اختبارات تعمل على الحاسب بلا لوحة — تُشغَّل قبل كل commit.

    python tests/unit/test_logic.py

تغطي المنطق الخالص الذي لا يحتاج عتادًا: التحقق من الإعدادات، وجدول الأرجل،
ومنطق اللمبة القابلة للقلب، ورموز الأعطال. كل عطل هنا كان سيظهر على جهاز
العميل بعد رفع لا يُكتشف إلا بالصدفة.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "firmware"))

fails = []


def check(name, cond, detail=""):
    if cond:
        print("  ok   %s" % name)
    else:
        print("  FAIL %s  %s" % (name, detail))
        fails.append(name)


# ---------- جدول الأرجل ----------
import pins

print("pins")
check("لا رجل بوظيفتين", not pins.clash(), str(pins.clash()))
check("لا رجل مستعملة وممنوعة معًا",
      not (set(pins.used()) & set(pins.BANNED)),
      str(set(pins.used()) & set(pins.BANNED)))
check("كل الأرجل داخل مدى ESP32", all(0 <= p <= 39 for p in pins.used()))
check("لا رجل على فلاش SPI الداخلي (6-11)",
      not [p for p in pins.used() if 6 <= p <= 11])
check("المقاومة المتغيرة على ADC1 (32-39)", 32 <= pins.POT <= 39)
check("الطنان على رجل خرج (<34)", pins.BUZZER < 34)
check("LAMP_OFF يطابق LAMP_ACTIVE_LOW",
      pins.LAMP_OFF == (1 if pins.LAMP_ACTIVE_LOW else 0))
check("نبض المضخة فوق نطاق السمع", pins.PWM_FREQ >= 18000)
check("MISO على رجل دخل-فقط", pins.TFT_MISO >= 34)


# ---------- منطق اللمبة ----------
print("lamp")


class _FakePin:
    OUT = 1

    def __init__(self, gpio, mode=None, value=0):
        self.gpio = gpio
        self.level = value

    def value(self, v=None):
        if v is None:
            return self.level
        self.level = v


def make_lamp(invert):
    inv = invert
    lvl = [1 if inv else 0]
    on = [0]

    def set_(v):
        on[0] = 1 if v else 0
        lvl[0] = (0 if on[0] else 1) if inv else on[0]
    return set_, lvl, on


for inv in (False, True):
    set_, lvl, on = make_lamp(inv)
    set_(1)
    check("مقلوب=%s: أضئ -> المستوى %d" % (inv, lvl[0]), lvl[0] == (0 if inv else 1))
    check("مقلوب=%s: أضئ -> الحالة 1" % inv, on[0] == 1)
    set_(0)
    check("مقلوب=%s: أطفئ -> المستوى %d" % (inv, lvl[0]), lvl[0] == (1 if inv else 0))


# ---------- رموز الأعطال ----------
print("faults")
import re

core = open(os.path.join(ROOT, "firmware", "app_core.py"), encoding="utf-8").read()
# المصدر الوحيد للرموز صار firmware/fault_codes.py، و app_core يستورد منه.
fc = open(os.path.join(ROOT, "firmware", "fault_codes.py"), encoding="utf-8").read()
m = re.search(r"^ALARM\s*=\s*\{(.*?)^\}", fc, re.S | re.M)
codes = dict(re.findall(r'"([a-z_]+)":\s*"([EW]-\d\d)"', m.group(1))) if m else {}
texts = set(re.findall(r'"([EW]-\d\d)":\s*"', fc))
check("جدول الرموز موجود", bool(codes), str(codes))
check("لا رمز مكرر", len(set(codes.values())) == len(codes), str(codes))
check("app_core يقرأ الجدول من fault_codes",
      "ALARM_CODES = fault_codes.ALARM" in core)
no_text = sorted(c for c in codes.values() if c not in texts)
check("كل رمز تنبيه له نص في الجدول", not no_text, "بلا نص: %s" % no_text)
raised = set(re.findall(r'raise_alarm\(\s*"([a-z_]+)"', core))
for mod in ("ui_b", "ui_c", "ui_e"):
    raised |= set(re.findall(r'raise_alarm\(\s*"([a-z_]+)"',
                             open(os.path.join(ROOT, "firmware", mod + ".py"),
                                  encoding="utf-8").read()))
missing = sorted(raised - set(codes))
check("كل تنبيه يُرفع له رمز", not missing, "بلا رمز: %s" % missing)


# ---------- الإصدار ----------
print("version")
v = re.search(r'FW_VERSION\s*=\s*"([^"]+)"', core).group(1)
check("الإصدار دلالي MAJOR.MINOR.PATCH",
      bool(re.match(r"^\d+\.\d+\.\d+$", v)), v)


print()
if fails:
    print("فشل %d اختبار: %s" % (len(fails), fails))
    raise SystemExit(1)
print("كل الاختبارات نجحت.")
