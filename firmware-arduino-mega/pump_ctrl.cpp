#include "pump_ctrl.h"
#include "pins.h"
#include "config.h"

PumpController gPump;

static volatile uint32_t s_flowPulses   = 0;
static volatile uint32_t s_lastPulseUs  = 0;

static void flowISR() {
    uint32_t nowUs = micros();
    // فلتر نبضات طفيلية وتشويش المحرك (أقل من 1500 ميكروثانية يُرفض)
    if ((uint32_t)(nowUs - s_lastPulseUs) > 1500UL) {
        s_flowPulses++;
        s_lastPulseUs = nowUs;
    }
}

void PumpController::initTimer4_20kHz() {
    pinMode(PIN_RPWM, OUTPUT);
    pinMode(PIN_LPWM, OUTPUT);
    pinMode(PIN_MOTOR_EN, OUTPUT);
    digitalWrite(PIN_RPWM, LOW);
    digitalWrite(PIN_LPWM, LOW);
    digitalWrite(PIN_MOTOR_EN, LOW);

    // Timer 4: Phase & Frequency Correct PWM, TOP = ICR4 (WGM43=1, WGM42:0=0)
    // f_pwm = 16,000,000 / (2 * 1 * 400) = 20,000 Hz (20 kHz صامت)
    noInterrupts();
    TCCR4A = 0;
    TCCR4B = _BV(WGM43) | _BV(CS40); // Prescaler = 1
    ICR4   = 400;
    OCR4A  = 0;
    OCR4B  = 0;
    interrupts();
}

void PumpController::writePwmA(uint16_t duty) {
    if (duty == 0) {
        TCCR4A &= ~(_BV(COM4A1) | _BV(COM4A0));
        digitalWrite(PIN_RPWM, LOW);
        OCR4A = 0;
    } else {
        if (duty > 400) duty = 400;
        OCR4A = duty;
        TCCR4A = (TCCR4A & ~_BV(COM4A0)) | _BV(COM4A1);
    }
}

void PumpController::writePwmB(uint16_t duty) {
    if (duty == 0) {
        TCCR4A &= ~(_BV(COM4B1) | _BV(COM4B0));
        digitalWrite(PIN_LPWM, LOW);
        OCR4B = 0;
    } else {
        if (duty > 400) duty = 400;
        OCR4B = duty;
        TCCR4A = (TCCR4A & ~_BV(COM4B0)) | _BV(COM4B1);
    }
}

void PumpController::begin() {
    initTimer4_20kHz();

    pinMode(PIN_FLOW, INPUT_PULLUP);
    attachInterrupt(digitalPinToInterrupt(PIN_FLOW), flowISR, FALLING);

    pinMode(PIN_FLOAT_SW, INPUT_PULLUP);
    pinMode(PIN_CUP_SW, INPUT_PULLUP);

    _smoothPotRaw = analogRead(PIN_POT);
    readPotPct();
    _lastFlowCalcMs = millis();
}

void PumpController::setSpeedPct(uint8_t pct, bool reverse) {
    pct = constrain(pct, (uint8_t)0, (uint8_t)100);
    _currentPct = pct;
    if (pct == 0) {
        stop(false);
        return;
    }

    // تحويل 1..100% إلى مدى PWM آمن (80..380 من 400)
    uint16_t duty = map(pct, 1, 100, 80, 380);
    digitalWrite(PIN_MOTOR_EN, HIGH);
    if (!reverse) {
        writePwmB(0);
        writePwmA(duty);
    } else {
        writePwmA(0);
        writePwmB(duty);
    }
    _running = true;
}

void PumpController::stop(bool withBrake) {
    writePwmA(0);
    writePwmB(0);
    if (withBrake && gCfg.cfg.brakeMs > 0) {
        // فرملة ديناميكية قصيرة عبر إبقاء EN مفعّل مع RPWM=0, LPWM=0
        digitalWrite(PIN_MOTOR_EN, HIGH);
        delay(min((uint16_t)150, gCfg.cfg.brakeMs));
    }
    digitalWrite(PIN_MOTOR_EN, LOW);
    _running    = false;
    _currentPct = 0;
}

uint8_t PumpController::readPotPct() {
    uint16_t raw = analogRead(PIN_POT);
    _smoothPotRaw = (_smoothPotRaw * 3 + raw) >> 2;
    if (_smoothPotRaw <= 25) {
        _potPct = 0;
    } else {
        _potPct = constrain(map(_smoothPotRaw, 25, 1015, 1, 90), 1, 90);
    }
    return _potPct;
}

uint8_t PumpController::targetSpeedPct() {
    if (gCfg.cfg.spdMode == 1) {
        return gCfg.cfg.spdFixed;
    }
    uint8_t p = readPotPct();
    return (p > 0) ? p : 10;
}

void PumpController::resetFlow() {
    noInterrupts();
    s_flowPulses = 0;
    interrupts();
    _lastPulsesSnap = 0;
    _flowMlPerSec   = 0.0f;
}

uint32_t PumpController::getPulses() const {
    noInterrupts();
    uint32_t p = s_flowPulses;
    interrupts();
    return p;
}

float PumpController::getDispensedMl(float calK) const {
    if (calK <= 0.0f) return 0.0f;
    return (float)getPulses() * (1000.0f / calK);
}

void PumpController::update() {
    readPotPct();

    uint32_t now = millis();
    if ((uint32_t)(now - _lastFlowCalcMs) >= 250UL) {
        uint32_t dtMs = now - _lastFlowCalcMs;
        _lastFlowCalcMs = now;
        if (!_running) {
            // تصفير معدل التدفق عند التوقف لمنع القيم الوهمية
            _flowMlPerSec = 0.0f;
            _lastPulsesSnap = getPulses();
        } else {
            uint32_t cur = getPulses();
            uint32_t dp  = cur - _lastPulsesSnap;
            _lastPulsesSnap = cur;
            float ml = (float)dp * (1000.0f / gCfg.cfg.calK);
            _flowMlPerSec = (ml * 1000.0f) / (float)dtMs;
        }
    }
}

bool PumpController::isTankLow() const {
    if (!gCfg.cfg.floatEn) return false;
    return digitalRead(PIN_FLOAT_SW) == HIGH; // HIGH = العوامة مفتوحة (نقص)
}

bool PumpController::isBottlePresent() const {
    if (!gCfg.cfg.cupEn) return true;
    return digitalRead(PIN_CUP_SW) == LOW; // LOW = العبوة موجودة
}
