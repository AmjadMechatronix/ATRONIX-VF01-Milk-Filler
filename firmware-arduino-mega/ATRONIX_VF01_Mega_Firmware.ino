// ============================================================================
// ATRONIX VF-01 Pro — Arduino Mega 2560 Firmware
// نظام تعبئة الألبان الصناعي (نسخة Arduino Mega المستقلة الاحترافية)
// ============================================================================
#include <Arduino.h>
#include <SPI.h>
#include <avr/wdt.h>
#include "pins.h"
#include "config.h"
#include "pump_ctrl.h"
#include "input_io.h"
#include "tft_ili9488.h"
#include "ui_manager.h"

static uint32_t probeSpiReg(uint8_t cmd) {
    uint32_t v = 0;
    SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));
    digitalWrite(PIN_TFT_CS, LOW);
    digitalWrite(PIN_TFT_DC, LOW);
    SPI.transfer(cmd);
    digitalWrite(PIN_TFT_DC, HIGH);
    for (uint8_t i = 0; i < 4; ++i) {
        v = (v << 8) | SPI.transfer(0x00);
    }
    digitalWrite(PIN_TFT_CS, HIGH);
    SPI.endTransaction();
    return v;
}

static void runScreenSelfTest() {
    pinMode(PIN_TFT_MISO, INPUT_PULLUP);
    delay(2);
    Serial.print(F("MISO_IDLE=")); Serial.println(digitalRead(PIN_TFT_MISO));
    Serial.print(F("REG_0x04=0x")); Serial.println(probeSpiReg(0x04), HEX);
    Serial.print(F("REG_0x09=0x")); Serial.println(probeSpiReg(0x09), HEX);
    Serial.print(F("REG_0xD3=0x")); Serial.println(probeSpiReg(0xD3), HEX);

    // اختبار سريع للألوان الأساسية (أحمر -> أخضر -> أزرق)
    gTft.fillRect(0,   0, 160, 320, rgb(220, 38, 38));
    gTft.fillRect(160, 0, 160, 320, rgb(16, 185, 129));
    gTft.fillRect(320, 0, 160, 320, rgb(37, 99, 235));
    delay(350);
}

void setup() {
    wdt_disable();
    Serial.begin(115200);
    Serial.println(F("ATRONIX VF-01 Pro Mega Booting..."));

    // 1. تثبيت أرجل المضخة واللمبات فوراً قبل أي تهيئة
    gPump.begin();
    gIO.begin();

    // 2. تحميل الإعدادات والإحصائيات من EEPROM مع فحص CRC
    gCfg.load();

    // 3. تهيئة شاشة ILI9488 SPI + فحص سريع ثم رسم الواجهة
    gTft.begin();
    runScreenSelfTest();
    gUI.begin();

    // 4. تفعيل حارس النظام Watchdog (4 ثوانٍ)
    wdt_enable(WDTO_4S);
    Serial.println(F("System Ready."));
}

void loop() {
    wdt_reset();
    gIO.update();
    gPump.update();
    gUI.update();
}
