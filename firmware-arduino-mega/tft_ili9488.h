#pragma once
#include <Arduino.h>

constexpr uint16_t TFT_W = 480;
constexpr uint16_t TFT_H = 320;

constexpr uint32_t rgb(uint8_t r, uint8_t g, uint8_t b) {
    return ((uint32_t)r << 16) | ((uint32_t)g << 8) | (uint32_t)b;
}

class TftILI9488 {
public:
    void begin();
    uint32_t readIdD3();
    void setAddrWindow(uint16_t x0, uint16_t y0, uint16_t x1, uint16_t y1);

    void fillScreen(uint32_t color);
    void fillRect(int16_t x, int16_t y, int16_t w, int16_t h, uint32_t color);
    void drawRect(int16_t x, int16_t y, int16_t w, int16_t h, uint32_t color);
    void drawHLine(int16_t x, int16_t y, int16_t w, uint32_t color);
    void drawVLine(int16_t x, int16_t y, int16_t h, uint32_t color);
    void fillRoundRect(int16_t x, int16_t y, int16_t w, int16_t h, int16_t r, uint32_t color);
    void drawRoundRect(int16_t x, int16_t y, int16_t w, int16_t h, int16_t r, uint32_t color);

    void drawChar(int16_t x, int16_t y, char c, uint32_t fg, uint32_t bg, uint8_t scale = 1, bool transparentBg = false);
    void drawText(int16_t x, int16_t y, const char* txt, uint32_t fg, uint32_t bg = 0, uint8_t scale = 1, bool transparentBg = true);
    void drawTextCentered(int16_t cx, int16_t y, const char* txt, uint32_t fg, uint32_t bg = 0, uint8_t scale = 1, bool transparentBg = true);

private:
    bool _rgb565 = false;
    void writeCmd(uint8_t cmd);
    void writeCmdData(uint8_t cmd, const uint8_t* data, uint8_t len);
    void writeCmdDataPgm(uint8_t cmd, const uint8_t* pgmData, uint8_t len);
    void pushColorPixels(uint32_t color, uint32_t count);
};

extern TftILI9488 gTft;
