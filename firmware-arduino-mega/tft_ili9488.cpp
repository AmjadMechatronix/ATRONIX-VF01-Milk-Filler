#include "tft_ili9488.h"
#include "pins.h"
#include <SPI.h>
#include <avr/pgmspace.h>

TftILI9488 gTft;

// ── خط 5x7 قياسي مخزّن في Flash (PROGMEM) لتوفير ذاكرة SRAM ─────────────────
static const uint8_t FONT5X7[] PROGMEM = {
    0x00,0x00,0x00,0x00,0x00, // 32 ' '
    0x00,0x00,0x5F,0x00,0x00, // 33 '!'
    0x00,0x07,0x00,0x07,0x00, // 34 '"'
    0x14,0x7F,0x14,0x7F,0x14, // 35 '#'
    0x24,0x2A,0x7F,0x2A,0x12, // 36 '$'
    0x23,0x13,0x08,0x64,0x62, // 37 '%'
    0x36,0x49,0x55,0x22,0x50, // 38 '&'
    0x00,0x05,0x03,0x00,0x00, // 39 '''
    0x00,0x1C,0x22,0x41,0x00, // 40 '('
    0x00,0x41,0x22,0x1C,0x00, // 41 ')'
    0x14,0x08,0x3E,0x08,0x14, // 42 '*'
    0x08,0x08,0x3E,0x08,0x08, // 43 '+'
    0x00,0x50,0x30,0x00,0x00, // 44 ','
    0x08,0x08,0x08,0x08,0x08, // 45 '-'
    0x00,0x60,0x60,0x00,0x00, // 46 '.'
    0x20,0x10,0x08,0x04,0x02, // 47 '/'
    0x3E,0x51,0x49,0x45,0x3E, // 48 '0'
    0x00,0x42,0x7F,0x40,0x00, // 49 '1'
    0x42,0x61,0x51,0x49,0x46, // 50 '2'
    0x21,0x41,0x45,0x4B,0x31, // 51 '3'
    0x18,0x14,0x12,0x7F,0x10, // 52 '4'
    0x27,0x45,0x45,0x45,0x39, // 53 '5'
    0x3C,0x4A,0x49,0x49,0x30, // 54 '6'
    0x01,0x71,0x09,0x05,0x03, // 55 '7'
    0x36,0x49,0x49,0x49,0x36, // 56 '8'
    0x06,0x49,0x49,0x29,0x1E, // 57 '9'
    0x00,0x36,0x36,0x00,0x00, // 58 ':'
    0x00,0x56,0x36,0x00,0x00, // 59 ';'
    0x08,0x14,0x22,0x41,0x00, // 60 '<'
    0x14,0x14,0x14,0x14,0x14, // 61 '='
    0x00,0x41,0x22,0x14,0x08, // 62 '>'
    0x02,0x01,0x51,0x09,0x06, // 63 '?'
    0x32,0x49,0x79,0x41,0x3E, // 64 '@'
    0x7E,0x11,0x11,0x11,0x7E, // 65 'A'
    0x7F,0x49,0x49,0x49,0x36, // 66 'B'
    0x3E,0x41,0x41,0x41,0x22, // 67 'C'
    0x7F,0x41,0x41,0x22,0x1C, // 68 'D'
    0x7F,0x49,0x49,0x49,0x41, // 69 'E'
    0x7F,0x09,0x09,0x09,0x01, // 70 'F'
    0x3E,0x41,0x49,0x49,0x7A, // 71 'G'
    0x7F,0x08,0x08,0x08,0x7F, // 72 'H'
    0x00,0x41,0x7F,0x41,0x00, // 73 'I'
    0x20,0x40,0x41,0x3F,0x01, // 74 'J'
    0x7F,0x08,0x14,0x22,0x41, // 75 'K'
    0x7F,0x40,0x40,0x40,0x40, // 76 'L'
    0x7F,0x02,0x0C,0x02,0x7F, // 77 'M'
    0x7F,0x04,0x08,0x10,0x7F, // 78 'N'
    0x3E,0x41,0x41,0x41,0x3E, // 79 'O'
    0x7F,0x09,0x09,0x09,0x06, // 80 'P'
    0x3E,0x41,0x51,0x21,0x5E, // 81 'Q'
    0x7F,0x09,0x19,0x29,0x46, // 82 'R'
    0x46,0x49,0x49,0x49,0x31, // 83 'S'
    0x01,0x01,0x7F,0x01,0x01, // 84 'T'
    0x3F,0x40,0x40,0x40,0x3F, // 85 'U'
    0x1F,0x20,0x40,0x20,0x1F, // 86 'V'
    0x3F,0x40,0x38,0x40,0x3F, // 87 'W'
    0x63,0x14,0x08,0x14,0x63, // 88 'X'
    0x07,0x08,0x70,0x08,0x07, // 89 'Y'
    0x61,0x51,0x49,0x45,0x43, // 90 'Z'
    0x00,0x7F,0x41,0x41,0x00, // 91 '['
    0x02,0x04,0x08,0x10,0x20, // 92 '\'
    0x00,0x41,0x41,0x7F,0x00, // 93 ']'
    0x04,0x02,0x01,0x02,0x04, // 94 '^'
    0x40,0x40,0x40,0x40,0x40, // 95 '_'
    0x00,0x01,0x02,0x04,0x00, // 96 '`'
    0x20,0x54,0x54,0x54,0x78, // 97 'a'
    0x7F,0x48,0x44,0x44,0x38, // 98 'b'
    0x38,0x44,0x44,0x44,0x20, // 99 'c'
    0x38,0x44,0x44,0x48,0x7F, // 100 'd'
    0x38,0x54,0x54,0x54,0x18, // 101 'e'
    0x08,0x7E,0x09,0x01,0x02, // 102 'f'
    0x0C,0x52,0x52,0x52,0x3E, // 103 'g'
    0x7F,0x08,0x04,0x04,0x78, // 104 'h'
    0x00,0x44,0x7D,0x40,0x00, // 105 'i'
    0x20,0x40,0x44,0x3D,0x00, // 106 'j'
    0x7F,0x10,0x28,0x44,0x00, // 107 'k'
    0x00,0x41,0x7F,0x40,0x00, // 108 'l'
    0x7C,0x04,0x18,0x04,0x78, // 109 'm'
    0x7C,0x08,0x04,0x04,0x78, // 110 'n'
    0x38,0x44,0x44,0x44,0x38, // 111 'o'
    0x7C,0x14,0x14,0x14,0x08, // 112 'p'
    0x08,0x14,0x14,0x18,0x7C, // 113 'q'
    0x7C,0x08,0x04,0x04,0x08, // 114 'r'
    0x48,0x54,0x54,0x54,0x20, // 115 's'
    0x04,0x3F,0x44,0x40,0x20, // 116 't'
    0x3C,0x40,0x40,0x20,0x7C, // 117 'u'
    0x1C,0x20,0x40,0x20,0x1C, // 118 'v'
    0x3C,0x40,0x30,0x40,0x3C, // 119 'w'
    0x44,0x28,0x10,0x28,0x44, // 120 'x'
    0x0C,0x50,0x50,0x50,0x3C, // 121 'y'
    0x44,0x64,0x54,0x4C,0x44, // 122 'z'
    0x00,0x08,0x36,0x41,0x00, // 123 '{'
    0x00,0x00,0x7F,0x00,0x00, // 124 '|'
    0x00,0x41,0x36,0x08,0x00, // 125 '}'
    0x10,0x08,0x08,0x10,0x08  // 126 '~'
};

// تسلسل التهيئة الكامل لـ ILI9488 (نفس _INIT_FULL المعتمد)
static const uint8_t INIT_E0[] PROGMEM = {0x00,0x03,0x09,0x08,0x16,0x0A,0x3F,0x78,0x4C,0x09,0x0A,0x08,0x16,0x1A,0x0F};
static const uint8_t INIT_E1[] PROGMEM = {0x00,0x16,0x19,0x03,0x0F,0x05,0x32,0x45,0x46,0x04,0x0E,0x0D,0x35,0x37,0x0F};
static const uint8_t INIT_C0[] PROGMEM = {0x17,0x15};
static const uint8_t INIT_C1[] PROGMEM = {0x41};
static const uint8_t INIT_C5[] PROGMEM = {0x00,0x12,0x80};
static const uint8_t INIT_B0[] PROGMEM = {0x00};
static const uint8_t INIT_B1[] PROGMEM = {0xA0};
static const uint8_t INIT_B4[] PROGMEM = {0x02};
static const uint8_t INIT_B6[] PROGMEM = {0x02,0x02,0x3B};
static const uint8_t INIT_B7[] PROGMEM = {0xC6};
static const uint8_t INIT_F7[] PROGMEM = {0xA9,0x51,0x2C,0x82};

static const SPISettings s_spiInit(4000000, MSBFIRST, SPI_MODE0);
static const SPISettings s_spiRun(TFT_SPI_HZ, MSBFIRST, SPI_MODE0);

void TftILI9488::writeCmd(uint8_t cmd) {
    digitalWrite(PIN_TFT_CS, LOW);
    digitalWrite(PIN_TFT_DC, LOW);
    SPI.transfer(cmd);
    digitalWrite(PIN_TFT_CS, HIGH);
}

void TftILI9488::writeCmdData(uint8_t cmd, const uint8_t* data, uint8_t len) {
    digitalWrite(PIN_TFT_CS, LOW);
    digitalWrite(PIN_TFT_DC, LOW);
    SPI.transfer(cmd);
    if (len > 0 && data) {
        digitalWrite(PIN_TFT_DC, HIGH);
        for (uint8_t i = 0; i < len; ++i) SPI.transfer(data[i]);
    }
    digitalWrite(PIN_TFT_CS, HIGH);
}

void TftILI9488::writeCmdDataPgm(uint8_t cmd, const uint8_t* pgmData, uint8_t len) {
    digitalWrite(PIN_TFT_CS, LOW);
    digitalWrite(PIN_TFT_DC, LOW);
    SPI.transfer(cmd);
    if (len > 0 && pgmData) {
        digitalWrite(PIN_TFT_DC, HIGH);
        for (uint8_t i = 0; i < len; ++i) {
            SPI.transfer(pgm_read_byte(pgmData + i));
        }
    }
    digitalWrite(PIN_TFT_CS, HIGH);
}

void TftILI9488::begin() {
    // تثبيت أرجل SPI CS كلها HIGH لمنع أي تعارض على الناقل
    pinMode(PIN_TFT_CS, OUTPUT);
    pinMode(PIN_TOUCH_CS, OUTPUT);
    pinMode(PIN_SD_CS, OUTPUT);
    digitalWrite(PIN_TFT_CS, HIGH);
    digitalWrite(PIN_TOUCH_CS, HIGH);
    digitalWrite(PIN_SD_CS, HIGH);

    pinMode(PIN_TFT_DC, OUTPUT);
    pinMode(PIN_TFT_RST, OUTPUT);
    digitalWrite(PIN_TFT_DC, LOW);

    SPI.begin();
    SPI.beginTransaction(s_spiInit);

    digitalWrite(PIN_TFT_RST, HIGH); delay(30);
    digitalWrite(PIN_TFT_RST, LOW);  delay(80);
    digitalWrite(PIN_TFT_RST, HIGH); delay(150);

    writeCmd(0x01); delay(150);

    // فتح قفل ST7796S (لا يؤثر على ILI9488) ثم فحص ID
    const uint8_t u1 = 0xC3, u2 = 0x96;
    writeCmdData(0xF0, &u1, 1);
    writeCmdData(0xF0, &u2, 1);

    writeCmdDataPgm(0xE0, INIT_E0, sizeof(INIT_E0)); delay(5);
    writeCmdDataPgm(0xE1, INIT_E1, sizeof(INIT_E1)); delay(5);
    writeCmdDataPgm(0xC0, INIT_C0, sizeof(INIT_C0)); delay(5);
    writeCmdDataPgm(0xC1, INIT_C1, sizeof(INIT_C1)); delay(5);
    writeCmdDataPgm(0xC5, INIT_C5, sizeof(INIT_C5)); delay(5);
    writeCmdDataPgm(0xB0, INIT_B0, sizeof(INIT_B0)); delay(5);
    writeCmdDataPgm(0xB1, INIT_B1, sizeof(INIT_B1)); delay(5);
    writeCmdDataPgm(0xB4, INIT_B4, sizeof(INIT_B4)); delay(5);
    writeCmdDataPgm(0xB6, INIT_B6, sizeof(INIT_B6)); delay(5);
    writeCmdDataPgm(0xB7, INIT_B7, sizeof(INIT_B7)); delay(5);
    writeCmdDataPgm(0xF7, INIT_F7, sizeof(INIT_F7)); delay(5);

    SPI.endTransaction();
    uint32_t d3 = readIdD3();
    SPI.beginTransaction(s_spiInit);
    uint16_t chip = (uint16_t)(d3 & 0xFFFF);
    _rgb565 = (chip == 0x7796 || chip == 0x9486 || chip == 0x9341);

    const uint8_t pixFmt = _rgb565 ? 0x55 : 0x66; // 0x55=RGB565 (ST7796), 0x66=RGB666 (ILI9488)
    const uint8_t madctl = (TFT_ROTATION == 1) ? 0x28 : 0xE8;
    writeCmdData(0x3A, &pixFmt, 1);
    writeCmdData(0x36, &madctl, 1);
    writeCmd(0x20);
    writeCmd(0x13);
    writeCmd(0x11); delay(150);
    writeCmd(0x29); delay(60);

    SPI.endTransaction();
    SPI.beginTransaction(s_spiRun);
    SPI.endTransaction();
}

uint32_t TftILI9488::readIdD3() {
    uint32_t id = 0;
    SPI.beginTransaction(s_spiInit);
    digitalWrite(PIN_TFT_CS, LOW);
    digitalWrite(PIN_TFT_DC, LOW);
    SPI.transfer(0xD3);
    digitalWrite(PIN_TFT_DC, HIGH);
    for (uint8_t i = 0; i < 4; ++i) {
        id = (id << 8) | SPI.transfer(0x00);
    }
    digitalWrite(PIN_TFT_CS, HIGH);
    SPI.endTransaction();
    return id;
}

void TftILI9488::setAddrWindow(uint16_t x0, uint16_t y0, uint16_t x1, uint16_t y1) {
    uint8_t caset[4] = { (uint8_t)(x0 >> 8), (uint8_t)(x0 & 0xFF), (uint8_t)(x1 >> 8), (uint8_t)(x1 & 0xFF) };
    uint8_t paset[4] = { (uint8_t)(y0 >> 8), (uint8_t)(y0 & 0xFF), (uint8_t)(y1 >> 8), (uint8_t)(y1 & 0xFF) };
    writeCmdData(0x2A, caset, 4);
    writeCmdData(0x2B, paset, 4);
    writeCmd(0x2C);
}

void TftILI9488::pushColorPixels(uint32_t color, uint32_t count) {
    uint8_t r = (color >> 16) & 0xFC;
    uint8_t g = (color >> 8)  & 0xFC;
    uint8_t b =  color        & 0xFC;

    digitalWrite(PIN_TFT_CS, LOW);
    digitalWrite(PIN_TFT_DC, HIGH);
    if (_rgb565) {
        uint16_t c565 = (((uint16_t)r & 0xF8) << 8) | (((uint16_t)g & 0xFC) << 3) | (b >> 3);
        uint8_t hi = c565 >> 8;
        uint8_t lo = c565 & 0xFF;
        while (count--) {
            SPDR = hi; while (!(SPSR & _BV(SPIF))) {}
            SPDR = lo; while (!(SPSR & _BV(SPIF))) {}
        }
    } else {
        // نقل مباشر عبر مسجل SPDR لتسريع الرسم ~3 أضعاف على ATmega2560
        while (count--) {
            SPDR = r; while (!(SPSR & _BV(SPIF))) {}
            SPDR = g; while (!(SPSR & _BV(SPIF))) {}
            SPDR = b; while (!(SPSR & _BV(SPIF))) {}
        }
    }
    digitalWrite(PIN_TFT_CS, HIGH);
}

void TftILI9488::fillScreen(uint32_t color) {
    fillRect(0, 0, TFT_W, TFT_H, color);
}

void TftILI9488::fillRect(int16_t x, int16_t y, int16_t w, int16_t h, uint32_t color) {
    if (w <= 0 || h <= 0) return;
    if (x < 0) { w += x; x = 0; }
    if (y < 0) { h += y; y = 0; }
    if (x >= (int16_t)TFT_W || y >= (int16_t)TFT_H) return;
    if (x + w > (int16_t)TFT_W) w = TFT_W - x;
    if (y + h > (int16_t)TFT_H) h = TFT_H - y;
    if (w <= 0 || h <= 0) return;

    SPI.beginTransaction(s_spiRun);
    setAddrWindow(x, y, x + w - 1, y + h - 1);
    pushColorPixels(color, (uint32_t)w * (uint32_t)h);
    SPI.endTransaction();
}

void TftILI9488::drawHLine(int16_t x, int16_t y, int16_t w, uint32_t color) {
    fillRect(x, y, w, 1, color);
}

void TftILI9488::drawVLine(int16_t x, int16_t y, int16_t h, uint32_t color) {
    fillRect(x, y, 1, h, color);
}

void TftILI9488::drawRect(int16_t x, int16_t y, int16_t w, int16_t h, uint32_t color) {
    drawHLine(x, y, w, color);
    drawHLine(x, y + h - 1, w, color);
    drawVLine(x, y, h, color);
    drawVLine(x + w - 1, y, h, color);
}

void TftILI9488::fillRoundRect(int16_t x, int16_t y, int16_t w, int16_t h, int16_t r, uint32_t color) {
    if (r <= 1) { fillRect(x, y, w, h, color); return; }
    fillRect(x + r, y, w - 2 * r, h, color);
    fillRect(x, y + r, r, h - 2 * r, color);
    fillRect(x + w - r, y + r, r, h - 2 * r, color);
    // تقريب الزوايا الدائرية
    int16_t f = 1 - r, ddFx = 1, ddFy = -2 * r, cx = 0, cy = r;
    while (cx < cy) {
        if (f >= 0) { cy--; ddFy += 2; f += ddFy; }
        cx++; ddFx += 2; f += ddFx;
        drawHLine(x + r - cx, y + r - cy, w - 2 * (r - cx), color);
        drawHLine(x + r - cx, y + h - 1 - r + cy, w - 2 * (r - cx), color);
        drawHLine(x + r - cy, y + r - cx, w - 2 * (r - cy), color);
        drawHLine(x + r - cy, y + h - 1 - r + cx, w - 2 * (r - cy), color);
    }
}

void TftILI9488::drawRoundRect(int16_t x, int16_t y, int16_t w, int16_t h, int16_t r, uint32_t color) {
    if (r <= 1) { drawRect(x, y, w, h, color); return; }
    drawHLine(x + r, y, w - 2 * r, color);
    drawHLine(x + r, y + h - 1, w - 2 * r, color);
    drawVLine(x, y + r, h - 2 * r, color);
    drawVLine(x + w - 1, y + r, h - 2 * r, color);
    int16_t f = 1 - r, ddFx = 1, ddFy = -2 * r, cx = 0, cy = r;
    while (cx < cy) {
        if (f >= 0) { cy--; ddFy += 2; f += ddFy; }
        cx++; ddFx += 2; f += ddFx;
        fillRect(x + r - cx, y + r - cy, 1, 1, color);
        fillRect(x + w - 1 - r + cx, y + r - cy, 1, 1, color);
        fillRect(x + r - cx, y + h - 1 - r + cy, 1, 1, color);
        fillRect(x + w - 1 - r + cx, y + h - 1 - r + cy, 1, 1, color);
        fillRect(x + r - cy, y + r - cx, 1, 1, color);
        fillRect(x + w - 1 - r + cy, y + r - cx, 1, 1, color);
        fillRect(x + r - cy, y + h - 1 - r + cx, 1, 1, color);
        fillRect(x + w - 1 - r + cy, y + h - 1 - r + cx, 1, 1, color);
    }
}

void TftILI9488::drawChar(int16_t x, int16_t y, char c, uint32_t fg, uint32_t bg, uint8_t scale, bool transparentBg) {
    if (c < 32 || c > 126) c = '?';
    uint16_t idx = (uint16_t)(c - 32) * 5;
    for (uint8_t col = 0; col < 5; ++col) {
        uint8_t line = pgm_read_byte(FONT5X7 + idx + col);
        for (uint8_t row = 0; row < 7; ++row) {
            bool on = (line & (1 << row)) != 0;
            if (on) {
                fillRect(x + col * scale, y + row * scale, scale, scale, fg);
            } else if (!transparentBg) {
                fillRect(x + col * scale, y + row * scale, scale, scale, bg);
            }
        }
    }
    if (!transparentBg) {
        fillRect(x + 5 * scale, y, scale, 7 * scale, bg);
    }
}

void TftILI9488::drawText(int16_t x, int16_t y, const char* txt, uint32_t fg, uint32_t bg, uint8_t scale, bool transparentBg) {
    if (!txt) return;
    int16_t cx = x;
    while (*txt) {
        drawChar(cx, y, *txt++, fg, bg, scale, transparentBg);
        cx += 6 * scale;
    }
}

void TftILI9488::drawTextCentered(int16_t cx, int16_t y, const char* txt, uint32_t fg, uint32_t bg, uint8_t scale, bool transparentBg) {
    if (!txt) return;
    int16_t w = (int16_t)strlen(txt) * 6 * scale - scale;
    drawText(cx - w / 2, y, txt, fg, bg, scale, transparentBg);
}
