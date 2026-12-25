# ILI9488 — تهيئة كاملة بسرعة منخفضة. أبسط وأضمن ملف اختبار.
# ATRONIX VF-01 Pro.  التشغيل في Thonny:  import tft_go
#
# لماذا هذا الملف: tft_test.py يستخدم تهيئة مختصرة. كثير من وحدات ILI9488
# لا تعمل بها وتعطي صورة مشبّكة، لأن مسجلات الطاقة والقاما و VCOM تبقى
# على قيم المصنع. هذه هي تسلسل التهيئة الكامل من ورقة البيانات.
import time
from machine import Pin, SPI

PIN_SCK, PIN_MOSI = 32, 4
PIN_CS, PIN_DC, PIN_RST = 26, 16, 15
# أرقام الأرجل أعلاه احتياطية فقط. إن وُجد pins.py على اللوحة فهو المصدر،
# فلا يتخلّف هذا الملف عن الفيرموير إذا تغيّرت رجل.
try:
    import pins
    PIN_SCK, PIN_MOSI = pins.TFT_SCK, pins.TFT_MOSI
    PIN_CS, PIN_DC, PIN_RST = pins.TFT_CS, pins.TFT_DC, pins.TFT_RST
    print("الأرجل من pins.py")
except ImportError:
    print("pins.py غير موجود — أستخدم الأرقام المكتوبة في هذا الملف")

BAUD = 4000000          # منخفضة عن قصد. ارفعها بعد نجاح الصورة.
W, H = 480, 320
MADCTL = 0x28           # أفقي 480x320

cs = Pin(PIN_CS, Pin.OUT, value=1)
dc = Pin(PIN_DC, Pin.OUT, value=0)
rst = Pin(PIN_RST, Pin.OUT, value=1)
spi = SPI(2, baudrate=BAUD, polarity=0, phase=0,
          sck=Pin(PIN_SCK), mosi=Pin(PIN_MOSI), miso=Pin(22))


def cmd(c, data=None):
    cs.value(0); dc.value(0)
    spi.write(bytes((c,)))
    if data:
        dc.value(1); spi.write(data)
    cs.value(1)


# تسلسل ILI9488 الكامل
INIT = (
    (0xE0, b'\x00\x03\x09\x08\x16\x0A\x3F\x78\x4C\x09\x0A\x08\x16\x1A\x0F'),  # قاما +
    (0xE1, b'\x00\x16\x19\x03\x0F\x05\x32\x45\x46\x04\x0E\x0D\x35\x37\x0F'),  # قاما -
    (0xC0, b'\x17\x15'),              # طاقة 1
    (0xC1, b'\x41'),                  # طاقة 2
    (0xC5, b'\x00\x12\x80'),          # VCOM
    (0x36, bytes((MADCTL,))),         # اتجاه
    (0x3A, b'\x66'),                  # 18-بت — ILI9488 لا يدعم 16-بت على SPI
    (0xB0, b'\x00'),                  # وضع الواجهة
    (0xB1, b'\xA0'),                  # تردد الإطار
    (0xB4, b'\x02'),                  # تحكم القلب
    (0xB6, b'\x02\x02\x3B'),          # تحكم العرض
    (0xB7, b'\xC6'),                  # ETMOD
    (0xF7, b'\xA9\x51\x2C\x82'),      # ضبط داخلي
)


def reset():
    print("reset + init @ %d Hz" % BAUD)
    cs.value(1); dc.value(0)
    rst.value(1); time.sleep_ms(50)
    rst.value(0); time.sleep_ms(120)
    rst.value(1); time.sleep_ms(200)
    cmd(0x01); time.sleep_ms(200)      # SWRESET
    for c, d in INIT:
        cmd(c, d)
        time.sleep_ms(5)
    cmd(0x11); time.sleep_ms(150)      # SLPOUT
    cmd(0x29); time.sleep_ms(80)       # DISPON


def win(x0, y0, x1, y1):
    cs.value(0)
    dc.value(0); spi.write(b'\x2A')
    dc.value(1); spi.write(bytes((x0 >> 8, x0 & 255, x1 >> 8, x1 & 255)))
    dc.value(0); spi.write(b'\x2B')
    dc.value(1); spi.write(bytes((y0 >> 8, y0 & 255, y1 >> 8, y1 & 255)))
    dc.value(0); spi.write(b'\x2C')
    dc.value(1)


def fill_rect(x, y, w, h, c):
    if w <= 0 or h <= 0:
        return
    row = bytes(c) * w
    win(x, y, x + w - 1, y + h - 1)
    for _ in range(h):
        spi.write(row)
    cs.value(1)


def fill(c):
    fill_rect(0, 0, W, H, c)


def run(hold_ms=1200):
    reset()
    for name, c in (("أحمر", (255, 0, 0)), ("أخضر", (0, 255, 0)), ("أزرق", (0, 0, 255)),
                    ("أبيض", (255, 255, 255)), ("أسود", (0, 0, 0))):
        print("  ", name)
        fill(c)
        time.sleep_ms(hold_ms)
    print("   إطار وزوايا")
    fill((0, 0, 0))
    fill_rect(0, 0, W, 8, (255, 255, 255))
    fill_rect(0, H - 8, W, 8, (255, 255, 255))
    fill_rect(0, 0, 8, H, (255, 255, 255))
    fill_rect(W - 8, 0, 8, H, (255, 255, 255))
    fill_rect(0, 0, 48, 48, (255, 0, 0))
    fill_rect(W - 48, 0, 48, 48, (0, 255, 0))
    fill_rect(0, H - 48, 48, 48, (0, 0, 255))
    fill_rect(W - 48, H - 48, 48, 48, (255, 255, 0))
    print("تم. المتوقع: إطار أبيض كامل + أحمر أعلى يسار، أخضر أعلى يمين،")
    print("             أزرق أسفل يسار، أصفر أسفل يمين.")
    print("نجح؟ ارفع السرعة:  tft_go.faster(20000000)  ثم  tft_go.run()")


def faster(hz=20000000):
    global BAUD
    BAUD = int(hz)
    spi.init(baudrate=BAUD)
    print("السرعة الآن", BAUD)


run()
