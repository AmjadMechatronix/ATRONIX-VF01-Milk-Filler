# اختبار توصيل وألوان شاشة ILI9488 — ATRONIX VF-01 Pro
# يُنسخ إلى اللوحة ويُشغَّل بـ:  import tft_test
# لا يعتمد على بقية الفيرموير: ينفع كفحص أسلاك سريع قبل أي برمجة.
import time
from machine import Pin, SPI

PIN_SCK, PIN_MOSI, PIN_MISO = 32, 4, 22
PIN_CS, PIN_DC, PIN_RST = 26, 16, 15
# أرقام الأرجل أعلاه احتياطية فقط. إن وُجد pins.py على اللوحة فهو المصدر،
# فلا يتخلّف هذا الملف عن الفيرموير إذا تغيّرت رجل.
try:
    import pins
    PIN_SCK, PIN_MOSI, PIN_MISO = pins.TFT_SCK, pins.TFT_MOSI, pins.TFT_MISO
    PIN_CS, PIN_DC, PIN_RST = pins.TFT_CS, pins.TFT_DC, pins.TFT_RST
    print("الأرجل من pins.py")
except ImportError:
    print("pins.py غير موجود — أستخدم الأرقام المكتوبة في هذا الملف")

BAUD = 20000000
W, H = 480, 320

RED    = (0xFF, 0x00, 0x00)
GREEN  = (0x00, 0xFF, 0x00)
BLUE   = (0x00, 0x00, 0xFF)
WHITE  = (0xFF, 0xFF, 0xFF)
BLACK  = (0x00, 0x00, 0x00)
YELLOW = (0xFF, 0xFF, 0x00)
CYAN   = (0x00, 0xFF, 0xFF)
MAGENTA = (0xFF, 0x00, 0xFF)


class Tft:
    def __init__(self):
        self.cs = Pin(PIN_CS, Pin.OUT, value=1)
        self.dc = Pin(PIN_DC, Pin.OUT, value=0)
        self.rst = Pin(PIN_RST, Pin.OUT, value=0)
        self.spi = SPI(2, baudrate=4000000, polarity=0, phase=0,
                       sck=Pin(PIN_SCK), mosi=Pin(PIN_MOSI), miso=Pin(PIN_MISO))
        self.buf = bytearray(480 * 3)
        self.reset()

    def cmd(self, c, data=None):
        self.cs.value(0); self.dc.value(0)
        self.spi.write(bytes((c,)))
        if data is not None:
            self.dc.value(1); self.spi.write(data)
        self.cs.value(1)

    def reset(self):
        self.cs.value(1); self.dc.value(0)
        self.rst.value(1); time.sleep_ms(30)
        self.rst.value(0); time.sleep_ms(80)
        self.rst.value(1); time.sleep_ms(150)
        self.cmd(0x01); time.sleep_ms(150)     # SWRESET
        self.cmd(0x11); time.sleep_ms(150)     # SLPOUT
        self.cmd(0x3A, b'\x66')                # 18-bit color
        self.cmd(0x36, b'\x28')                # MADCTL: landscape 480x320
        self.cmd(0x20)                         # INVOFF
        self.cmd(0x13)                         # NORON
        self.cmd(0x29); time.sleep_ms(60)      # DISPON
        self.spi.init(baudrate=BAUD)

    def probe(self):
        """قراءة مُعرّف الشاشة عبر MISO: دليل قاطع أن SCK/MOSI/CS/DC صحيحة.
        بعض اللوحات الرخيصة لا توصّل MISO، فالصفر لا يعني بالضرورة خطأ أسلاك."""
        self.spi.init(baudrate=1000000)
        out = {}
        for reg, name, exp in ((0x04, "RDDID", None), (0xD3, "RDID4", "00 00 94 88")):
            self.cs.value(0); self.dc.value(0)
            self.spi.write(bytes((reg,)))
            self.dc.value(1)
            buf = self.spi.read(5, 0x00)      # أول بايت وهمي
            self.cs.value(1)
            raw = " ".join("%02X" % b for b in buf[1:])
            out[name] = raw
            print("  %s (0x%02X): %s%s" % (name, reg, raw,
                  ("   [المتوقع %s]" % exp) if exp else ""))
        self.spi.init(baudrate=BAUD)
        vals = "".join(out.values()).replace(" ", "")
        if set(vals) <= set("0"):
            print("  ! كل القراءات أصفار: إما MISO غير موصول (طبيعي بكثير اللوحات)")
            print("    أو CS/SCK/MOSI خطأ. اكمل الاختبار وشوف هل تظهر الألوان.")
        elif set(vals) <= set("F"):
            print("  ! كل القراءات FF: الشاشة غير مغذّاة أو CS غير موصول.")
        elif "9488" in vals:
            print("  OK: تم التعرف على ILI9488 — الأسلاك صحيحة 100%.")
        else:
            print("  ملاحظة: مُعرّف غير متوقع — قد تكون الشاشة ILI9341 لا 9488.")
        return out

    def win(self, x0, y0, x1, y1):
        self.cs.value(0)
        self.dc.value(0); self.spi.write(b'\x2A')
        self.dc.value(1); self.spi.write(bytes((x0 >> 8, x0 & 255, x1 >> 8, x1 & 255)))
        self.dc.value(0); self.spi.write(b'\x2B')
        self.dc.value(1); self.spi.write(bytes((y0 >> 8, y0 & 255, y1 >> 8, y1 & 255)))
        self.dc.value(0); self.spi.write(b'\x2C')
        self.dc.value(1)

    def fill_rect(self, x, y, w, h, c):
        if w <= 0 or h <= 0:
            return
        b = self.buf
        for i in range(0, w * 3, 3):
            b[i] = c[0]; b[i + 1] = c[1]; b[i + 2] = c[2]
        row = memoryview(b)[:w * 3]
        self.win(x, y, x + w - 1, y + h - 1)
        for _ in range(h):
            self.spi.write(row)
        self.cs.value(1)

    def fill(self, c):
        self.fill_rect(0, 0, W, H, c)


def run(hold_ms=900):
    print("TFT test: SCK=%d MOSI=%d MISO=%d CS=%d DC=%d RST=%d @%dHz"
          % (PIN_SCK, PIN_MOSI, PIN_MISO, PIN_CS, PIN_DC, PIN_RST, BAUD))
    t = Tft()

    # 0) فحص الاتصال قبل الرسم
    print("  probe (MISO read-back)")
    t.probe()

    # 1) ألوان كاملة: لو ظهر اللون غلط فترتيب RGB/BGR أو MADCTL غير صحيح
    for name, c in (("RED", RED), ("GREEN", GREEN), ("BLUE", BLUE),
                    ("WHITE", WHITE), ("BLACK", BLACK)):
        print("  fill", name)
        t.fill(c)
        time.sleep_ms(hold_ms)

    # 2) أشرطة رأسية: تتحقق من عرض 480 ومن ثبات SPI
    print("  color bars")
    bars = (RED, GREEN, BLUE, YELLOW, CYAN, MAGENTA, WHITE, BLACK)
    bw = W // len(bars)
    for i, c in enumerate(bars):
        t.fill_rect(i * bw, 0, bw, H, c)
    time.sleep_ms(hold_ms * 2)

    # 3) إطار وزوايا: يتحقق من الأبعاد 480x320 ومن عدم وجود إزاحة
    print("  border + corners")
    t.fill(BLACK)
    t.fill_rect(0, 0, W, 6, WHITE)
    t.fill_rect(0, H - 6, W, 6, WHITE)
    t.fill_rect(0, 0, 6, H, WHITE)
    t.fill_rect(W - 6, 0, 6, H, WHITE)
    t.fill_rect(0, 0, 40, 40, RED)             # أعلى اليسار أحمر
    t.fill_rect(W - 40, 0, 40, 40, GREEN)      # أعلى اليمين أخضر
    t.fill_rect(0, H - 40, 40, 40, BLUE)       # أسفل اليسار أزرق
    t.fill_rect(W - 40, H - 40, 40, 40, YELLOW)  # أسفل اليمين أصفر
    print("TFT test done.")
    print("المتوقع: إطار أبيض كامل + أحمر أعلى يسار، أخضر أعلى يمين،")
    print("         أزرق أسفل يسار، أصفر أسفل يمين.")
    return t


run()
