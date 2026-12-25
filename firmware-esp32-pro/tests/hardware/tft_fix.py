# تشخيص جذري لشاشة SPI "مشبّكة" — ATRONIX VF-01 Pro
# يُرفع إلى اللوحة ويُشغَّل في Thonny:  import tft_fix
#
# ثلاث مراحل تلقائية:
#   المرحلة 1: كشف القصر والأسلاك المفتوحة على الخطوط الخمسة (بلا أدوات).
#   المرحلة 2: تجربة كل احتمالات تبادل SCK/MOSI و DC/CS — 4 تجارب، كل واحدة تعبئة حمراء.
#   المرحلة 3: تجربة نوع المتحكم وصيغة اللون (9488 18-بت / 9488 16-بت / 9341 / 9486).
#
# كل ما عليك: تراقب الشاشة وتكتب رقم التجربة التي ظهرت فيها الصورة صحيحة.
import time
from machine import Pin, SPI

A, B = 32, 4         # الخطان المحتملان لـ SCK و MOSI (GPIO2 مهجورة)
C, D = 16, 26        # الخطان المحتملان لـ DC و CS
RST = 15
SAFE_BAUD = 4000000  # سرعة منخفضة: تستبعد التشويش من المعادلة


# ---------- المرحلة 1: فحص كهربائي للخطوط ----------
def scan_lines():
    print("=" * 52)
    print("المرحلة 1: فحص الخطوط الخمسة")
    names = (("SCK/MOSI-a", A), ("SCK/MOSI-b", B), ("DC/CS-a", C), ("DC/CS-b", D), ("RESET", RST))
    bad = []
    for name, g in names:
        up = Pin(g, Pin.IN, Pin.PULL_UP)
        time.sleep_ms(5)
        vu = up.value()
        dn = Pin(g, Pin.IN, Pin.PULL_DOWN)
        time.sleep_ms(5)
        vd = dn.value()
        if vu == 0 and vd == 0:
            st = "! قصر إلى GND"
            bad.append((name, g, "GND"))
        elif vu == 1 and vd == 1:
            st = "! مشدود عاليًا بقوة (قصر إلى 3.3V أو مقاومة على الخط)"
            bad.append((name, g, "3V3"))
        else:
            st = "سليم (حر)"
        print("  GPIO%-2d %-11s up=%d dn=%d  %s" % (g, name, vu, vd, st))
    if bad:
        print("")
        print("! خطوط تقرأ مشدودة:", [(n, g) for n, g, w in bad])
        if any(g == 2 for n, g, w in bad):
            print("  تنبيه: GPIO2 موصولة بـ LED اللوحة في معظم أطقم DevKit،")
            print("  وذلك الحمل يسحبها إلى 0 أمام الشدّ الداخلي الضعيف. فقد تكون")
            print("  النتيجة إنذارًا كاذبًا. للحكم القاطع نفّذ:  tft_fix.check(2)")
        print("  الفحص يكمل على أي حال — المرحلة 2 هي الحكم الفعلي.")
    else:
        print("لا قصر. ملاحظة: هذا الفحص لا يكشف السلك المفتوح —")
        print("المرحلة 2 هي التي تكشفه.")
    return not bad


def check(g=2):
    """يفرّق بين قصر حقيقي وحمل LED اللوحة. يحتاج خطوة يدوية واحدة."""
    print("=" * 52)
    print("فحص قاطع للخط GPIO%d" % g)
    print("1) افصل الكهرباء عن اللوحة.")
    print("2) افصل سلك الشاشة عن GPIO%d فقط (اتركه معلقًا)." % g)
    print("3) أعد الكهرباء ونفّذ:  tft_fix.check(%d)" % g)
    print("")
    up = Pin(g, Pin.IN, Pin.PULL_UP); time.sleep_ms(5); vu = up.value()
    dn = Pin(g, Pin.IN, Pin.PULL_DOWN); time.sleep_ms(5); vd = dn.value()
    print("القراءة الآن: up=%d dn=%d" % (vu, vd))
    if vu == 1:
        print("→ الخط صار حرًّا بعد فصل السلك: القصر في وحدة الشاشة أو في السلك نفسه.")
        print("  افحص السلك وأطراف الشاشة. لا تُعد توصيله قبل الإصلاح.")
    elif vd == 0:
        print("→ الخط لا يزال مشدودًا إلى 0 والسلك مفصول: المصدر على لوحة ESP32 نفسها.")
        print("  على GPIO2 هذا طبيعي (LED اللوحة) ولا يمنع عمل SPI — تجاهله")
        print("  وأعد توصيل السلك ثم نفّذ:  tft_fix.scan_pins()")
        print("  على أي رجل أخرى فهذا عطب في اللوحة — انقل الخط لرجل حرة.")
    else:
        print("→ نتيجة غير حاسمة. أعد الفحص وتأكد أن السلك مفصول فعلًا.")


# ---------- سائق صغير قابل للتهيئة ----------
class Drv:
    def __init__(self, sck, mosi, dc, cs, mode, baud=SAFE_BAUD):
        self.w, self.h, self.bpp, self.madctl = mode
        self.cs = Pin(cs, Pin.OUT, value=1)
        self.dc = Pin(dc, Pin.OUT, value=0)
        self.rst = Pin(RST, Pin.OUT, value=1)
        self.spi = SPI(2, baudrate=baud, polarity=0, phase=0,
                       sck=Pin(sck), mosi=Pin(mosi), miso=Pin(22))
        self.init()

    def cmd(self, c, data=None):
        self.cs.value(0); self.dc.value(0)
        self.spi.write(bytes((c,)))
        if data:
            self.dc.value(1); self.spi.write(data)
        self.cs.value(1)

    def init(self):
        self.rst.value(1); time.sleep_ms(20)
        self.rst.value(0); time.sleep_ms(60)
        self.rst.value(1); time.sleep_ms(140)
        self.cmd(0x01); time.sleep_ms(140)                 # SWRESET
        self.cmd(0x11); time.sleep_ms(140)                 # SLPOUT
        self.cmd(0x3A, b'\x66' if self.bpp == 3 else b'\x55')
        self.cmd(0x36, bytes((self.madctl,)))
        self.cmd(0x20); self.cmd(0x13)
        self.cmd(0x29); time.sleep_ms(50)                  # DISPON

    def win(self, x0, y0, x1, y1):
        self.cs.value(0)
        self.dc.value(0); self.spi.write(b'\x2A')
        self.dc.value(1); self.spi.write(bytes((x0 >> 8, x0 & 255, x1 >> 8, x1 & 255)))
        self.dc.value(0); self.spi.write(b'\x2B')
        self.dc.value(1); self.spi.write(bytes((y0 >> 8, y0 & 255, y1 >> 8, y1 & 255)))
        self.dc.value(0); self.spi.write(b'\x2C')
        self.dc.value(1)

    def _px(self, r, g, b):
        if self.bpp == 3:
            return bytes((r, g, b))
        v = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
        return bytes((v >> 8, v & 255))

    def fill_rect(self, x, y, w, h, c):
        row = self._px(*c) * w
        self.win(x, y, x + w - 1, y + h - 1)
        for _ in range(h):
            self.spi.write(row)
        self.cs.value(1)

    def fill(self, c):
        self.fill_rect(0, 0, self.w, self.h, c)

    def close(self):
        try:
            self.spi.deinit()
        except Exception:
            pass


RED, GREEN, BLUE, WHITE, BLACK, YELLOW = ((255, 0, 0), (0, 255, 0), (0, 0, 255),
                                          (255, 255, 255), (0, 0, 0), (255, 255, 0))
M9488 = (480, 320, 3, 0x28)   # 18-بت
M9488_16 = (480, 320, 2, 0x28)
M9341 = (320, 240, 2, 0x28)
M9486 = (480, 320, 2, 0x28)


# ---------- المرحلة 2: تبادل الأرجل ----------
COMBOS = (
    ("SCK=%d MOSI=%d  DC=%d CS=%d" % (A, B, C, D), A, B, C, D),
    ("SCK=%d MOSI=%d  DC=%d CS=%d" % (B, A, C, D), B, A, C, D),
    ("SCK=%d MOSI=%d  DC=%d CS=%d" % (A, B, D, C), A, B, D, C),
    ("SCK=%d MOSI=%d  DC=%d CS=%d" % (B, A, D, C), B, A, D, C),
)


def scan_pins(hold=2200):
    print("=" * 52)
    print("المرحلة 2: أي توزيع أرجل هو الصحيح؟")
    print("راقب الشاشة. التجربة الصحيحة = شاشة حمراء كاملة نظيفة،")
    print("ثم شريط أبيض في الأعلى وأصفر في الأسفل.")
    for i, (label, sck, mosi, dc, cs) in enumerate(COMBOS, 1):
        print("\n  تجربة %d/4 — %s" % (i, label))
        try:
            d = Drv(sck, mosi, dc, cs, M9488)
            d.fill(RED)
            d.fill_rect(0, 0, d.w, 24, WHITE)
            d.fill_rect(0, d.h - 24, d.w, 24, YELLOW)
            time.sleep_ms(hold)
            d.fill(BLACK)
            d.close()
        except Exception as e:
            print("    فشل:", e)
        time.sleep_ms(250)
    print("\nاكتب رقم التجربة الناجحة، مثال:  tft_fix.pins(2)")
    print("لم تنجح أي واحدة؟ نفّذ:  tft_fix.modes()  (قد تكون الشاشة نوعًا آخر)")


_PICK = None


def pins(n):
    global _PICK
    _PICK = COMBOS[int(n) - 1]
    print("تم اختيار:", _PICK[0])
    print("الآن نفّذ:  tft_fix.modes()")
    return _PICK


# ---------- المرحلة 3: نوع المتحكم وصيغة اللون ----------
MODES = (
    ("ILI9488  480x320  18-بت", M9488),
    ("ILI9488  480x320  16-بت", M9488_16),
    ("ILI9486  480x320  16-بت", M9486),
    ("ILI9341  320x240  16-بت", M9341),
)


def modes(hold=2600):
    label, sck, mosi, dc, cs = _PICK or COMBOS[0]
    print("=" * 52)
    print("المرحلة 3: نوع المتحكم — على", label)
    print("الصحيح = أحمر ثم أخضر ثم أزرق بالترتيب، وإطار أبيض يلمس الحواف الأربع")
    print("بلا تشبيك ولا خطوط ولا تكرار للصورة.")
    for i, (name, mode) in enumerate(MODES, 1):
        print("\n  تجربة %d/4 — %s" % (i, name))
        try:
            d = Drv(sck, mosi, dc, cs, mode)
            for c in (RED, GREEN, BLUE):
                d.fill(c); time.sleep_ms(hold // 4)
            d.fill(BLACK)
            d.fill_rect(0, 0, d.w, 8, WHITE)
            d.fill_rect(0, d.h - 8, d.w, 8, WHITE)
            d.fill_rect(0, 0, 8, d.h, WHITE)
            d.fill_rect(d.w - 8, 0, 8, d.h, WHITE)
            time.sleep_ms(hold)
            d.close()
        except Exception as e:
            print("    فشل:", e)
        time.sleep_ms(250)
    print("\nاكتب رقم التجربة الناجحة، مثال:  tft_fix.done(1)")


def done(n):
    label, sck, mosi, dc, cs = _PICK or COMBOS[0]
    name, mode = MODES[int(n) - 1]
    w, h, bpp, madctl = mode
    print("=" * 52)
    print("النتيجة النهائية:")
    print("  %s" % label)
    print("  RESET=%d" % RST)
    print("  %s" % name)
    print("")
    print("ضع هذه القيم في app_core.py و main.py و tft_test.py:")
    print("  PIN_TFT_SCK  = %d" % sck)
    print("  PIN_TFT_MOSI = %d" % mosi)
    print("  PIN_TFT_DC   = %d" % dc)
    print("  PIN_TFT_CS   = %d" % cs)
    print("  PIN_TFT_RST  = %d" % RST)
    print("  الأبعاد %dx%d ، %d بايت/بكسل ، MADCTL=0x%02X" % (w, h, bpp, madctl))
    print("")
    print("أرسل هذه الأسطر لـ Claude ليعدّل الفيرموير.")


print("tft_fix جاهز.")
scan_lines()
scan_pins()
