#pragma once
#include <Arduino.h>

class PumpController {
public:
    void begin();
    void update(); // يُستدعى في كل دورة loop() لتحديث القراءة والسرعة

    // التحكم بالمضخة (0..100%)
    void setSpeedPct(uint8_t pct, bool reverse = false);
    void stop(bool withBrake = false);
    bool isRunning() const { return _running; }
    uint8_t currentSpeedPct() const { return _currentPct; }

    // قراءة المقاومة المتغيرة (0..90%)
    uint8_t readPotPct();
    uint8_t targetSpeedPct(); // يرجع سرعة المقاومة أو السرعة الثابتة حسب الإعداد

    // حساس التدفق YF-S201 (مع فلتر 1500us)
    void resetFlow();
    uint32_t getPulses() const;
    float getDispensedMl(float calK) const;
    float getFlowRateMlPerSec() const { return _flowMlPerSec; }

    // حساسات السلامة
    bool isTankLow() const;
    bool isBottlePresent() const;

private:
    void initTimer4_20kHz();
    void writePwmA(uint16_t duty);
    void writePwmB(uint16_t duty);

    bool     _running      = false;
    uint8_t  _currentPct   = 0;
    uint16_t _smoothPotRaw = 0;
    uint8_t  _potPct       = 0;

    uint32_t _lastFlowCalcMs = 0;
    uint32_t _lastPulsesSnap = 0;
    float    _flowMlPerSec   = 0.0f;
};

extern PumpController gPump;
