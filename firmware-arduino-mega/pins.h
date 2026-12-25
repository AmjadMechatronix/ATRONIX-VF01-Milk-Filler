#pragma once
#include <Arduino.h>

// ============================================================================
// ATRONIX VF-01 Pro — Arduino Mega 2560 Pinout Contract (Single Source)
// لا تكرر أي رقم رجل في ملف آخر. عدّل هنا فقط.
// ============================================================================

// ── 1. شاشة ILI9488 480x320 (Hardware SPI على الميجا D50-D53) ────────────────
// تنبيه عتادي مهم: الميجا يعمل بمنطق 5V بينما ILI9488 يعمل بمنطق 3.3V.
// استخدم محول مستوى (Level Shifter) أو مقسم جهد 1k/2k على خطوط الإشارة
// (SCK, MOSI, CS, DC, RST) إذا لم تكن الشاشة تحتوي على منظم ومحول مدمج.
constexpr uint8_t PIN_TFT_MISO  = 50;  // Hardware SPI MISO (اختياري/غير موصول للرسم)
constexpr uint8_t PIN_TFT_MOSI  = 51;  // Hardware SPI MOSI
constexpr uint8_t PIN_TFT_SCK   = 52;  // Hardware SPI SCK
constexpr uint8_t PIN_TFT_CS    = 53;  // Hardware SPI SS (يجب أن يكون OUTPUT دائماً)
constexpr uint8_t PIN_TFT_DC    = 49;  // Data / Command (RS)
constexpr uint8_t PIN_TFT_RST   = 48;  // Hardware Reset (نبضة 80ms عند الإقلاع)
constexpr uint8_t PIN_TOUCH_CS  = 47;  // يُشد إلى HIGH لمنع تداخل SPI إن وُجد لمس
constexpr uint8_t PIN_SD_CS     = 46;  // يُشد إلى HIGH لمنع تداخل SPI إن وُجد قارئ SD

constexpr uint8_t  TFT_ROTATION = 1;       // 1 = أفقي 480x320
constexpr uint32_t TFT_SPI_HZ   = 2000000; // 2 MHz لضمان نقاء الألوان على أسلاك التوصيل

// ── 2. المضخة عبر درايفر BTS7960 / IBT-2 (تردد 20 kHz على Timer4) ──────────
// Timer4 يتحكم بـ D6 (OC4A), D7 (OC4B), D8 (OC4C) -> يترك Timer0 (millis) و Timer1/3 حرة
constexpr uint8_t PIN_RPWM      = 6;   // OC4A — PWM أمامي (20 kHz صامت)
constexpr uint8_t PIN_LPWM      = 7;   // OC4B — PWM عكسي (مطفأ في الضخ الأمامي)
constexpr uint8_t PIN_MOTOR_EN  = 8;   // R_EN + L_EN معاً (HIGH = تفعيل)
constexpr uint32_t PUMP_PWM_HZ  = 20000;

// ── 3. أزرار التحكم الستة (كل زر بين الرجل و GND — INPUT_PULLUP) ───────────
constexpr uint8_t PIN_BTN_BACK  = 22;
constexpr uint8_t PIN_BTN_UP    = 23;
constexpr uint8_t PIN_BTN_RIGHT = 24;
constexpr uint8_t PIN_BTN_DOWN  = 25;
constexpr uint8_t PIN_BTN_LEFT  = 26;
constexpr uint8_t PIN_BTN_OK    = 27;

// ── 4. لمبات الحالة والطنان (MOSFET / Relay) ───────────────────────────────
constexpr bool    LAMP_ACTIVE_LOW = false; // اجعلها true لريلاي يعمل بالمنخفض
constexpr uint8_t PIN_LAMP_RUN    = 30;    // لمبة التشغيل
constexpr uint8_t PIN_LAMP_ALM    = 31;    // لمبة التنبيه / العطل
constexpr uint8_t PIN_BUZZER      = 32;    // الطنان (Buzzer)

// ── 5. الحساسات والمقاومة المتغيرة ──────────────────────────────────────────
constexpr uint8_t PIN_FLOW      = 2;   // حساس التدفق YF-S201 (INT4 على الميجا)
constexpr uint8_t PIN_POT       = A0;  // مقاومة متغيرة 10k B لضبط السرعة (0-90%)
constexpr uint8_t PIN_FLOAT_SW  = 34;  // حساس مستوى الخزان (INPUT_PULLUP: LOW = ممتلئ/آمن أو حسب الإعداد)
constexpr uint8_t PIN_CUP_SW    = 35;  // حساس وجود العبوة (INPUT_PULLUP: LOW = العبوة موجودة)

// ── فحص عدم تعارض الأرجل وقت الترجمة (C++11 Compile-Time Pin Clash Guard) ─
constexpr uint8_t ALL_USED_PINS[] = {
    PIN_TFT_MISO, PIN_TFT_MOSI, PIN_TFT_SCK, PIN_TFT_CS,
    PIN_TFT_DC, PIN_TFT_RST, PIN_TOUCH_CS, PIN_SD_CS,
    PIN_RPWM, PIN_LPWM, PIN_MOTOR_EN,
    PIN_BTN_BACK, PIN_BTN_UP, PIN_BTN_RIGHT, PIN_BTN_DOWN, PIN_BTN_LEFT, PIN_BTN_OK,
    PIN_LAMP_RUN, PIN_LAMP_ALM, PIN_BUZZER,
    PIN_FLOW, PIN_FLOAT_SW, PIN_CUP_SW
};
constexpr size_t ALL_USED_COUNT = sizeof(ALL_USED_PINS) / sizeof(ALL_USED_PINS[0]);

constexpr bool checkPairConflict(size_t i, size_t j) {
    return (i >= ALL_USED_COUNT) ? false :
           (ALL_USED_PINS[i] == 0 || ALL_USED_PINS[i] == 1) ? true :
           (j >= ALL_USED_COUNT) ? checkPairConflict(i + 1, i + 2) :
           (ALL_USED_PINS[i] == ALL_USED_PINS[j]) ? true :
           checkPairConflict(i, j + 1);
}
static_assert(!checkPairConflict(0, 1), "PIN CONFLICT DETECTED IN pins.h!");
