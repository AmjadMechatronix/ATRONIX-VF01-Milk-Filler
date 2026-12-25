#include "input_io.h"
#include "pins.h"
#include "config.h"

InputIO gIO;

constexpr uint16_t DEBOUNCE_MS     = 45;
constexpr uint16_t REPEAT_DELAY_MS = 700;
constexpr uint16_t REPEAT_RATE_MS  = 160;

void InputIO::begin() {
    const uint8_t mapPins[BTN_COUNT] = {
        PIN_BTN_BACK, PIN_BTN_UP, PIN_BTN_RIGHT,
        PIN_BTN_DOWN, PIN_BTN_LEFT, PIN_BTN_OK
    };
    const bool mapRep[BTN_COUNT] = { false, true, true, true, true, false };

    for (uint8_t i = 0; i < BTN_COUNT; ++i) {
        _btns[i].pin        = mapPins[i];
        _btns[i].repeat     = mapRep[i];
        pinMode(_btns[i].pin, INPUT_PULLUP);
        delay(2);
        bool raw = (digitalRead(_btns[i].pin) == LOW);
        _btns[i].stable     = raw;
        _btns[i].lastRaw    = raw;
        _btns[i].debounceMs = millis();
        _btns[i].downMs     = 0;
        _btns[i].nextRepMs  = 0;
        _btns[i].evPress    = false;
        _btns[i].evHold     = false;
        _btns[i].holdFired  = false;
    }

    pinMode(PIN_LAMP_RUN, OUTPUT);
    pinMode(PIN_LAMP_ALM, OUTPUT);
    setRunLamp(false);
    setAlarmLamp(false);

    pinMode(PIN_BUZZER, OUTPUT);
    digitalWrite(PIN_BUZZER, LOW);
}

void InputIO::update() {
    uint32_t now = millis();

    for (uint8_t i = 0; i < BTN_COUNT; ++i) {
        BtnState& b = _btns[i];
        bool raw = (digitalRead(b.pin) == LOW);
        if (raw != b.lastRaw) {
            b.lastRaw    = raw;
            b.debounceMs = now;
        }
        if ((uint32_t)(now - b.debounceMs) >= DEBOUNCE_MS) {
            if (raw != b.stable) {
                b.stable = raw;
                if (b.stable) {
                    b.evPress   = true;
                    b.downMs    = now;
                    b.nextRepMs = now + REPEAT_DELAY_MS;
                    b.holdFired = false;
                }
            } else if (b.stable) {
                if (!b.holdFired && (uint32_t)(now - b.downMs) >= REPEAT_DELAY_MS) {
                    b.holdFired = true;
                    b.evHold    = true;
                }
                if (b.repeat && (int32_t)(now - b.nextRepMs) >= 0) {
                    b.evPress   = true;
                    b.nextRepMs = now + REPEAT_RATE_MS;
                }
            }
        }
    }

    // تحديث الطنان غير الحاجب
    if (_buzCount > 0 && (int32_t)(now - _buzOffMs) >= 0) {
        if (_buzHigh) {
            noTone(PIN_BUZZER);
            _buzHigh = false;
            _buzCount--;
            if (_buzCount > 0) {
                _buzOffMs = now + 70;
            }
        } else {
            tone(PIN_BUZZER, _buzFreq);
            _buzHigh  = true;
            _buzOffMs = now + 90;
        }
    }
}

BtnEvent InputIO::poll(BtnId id) {
    BtnState& b = _btns[id];
    BtnEvent ev { b.evPress, b.evHold, b.stable };
    b.evPress = false;
    b.evHold  = false;
    return ev;
}

bool InputIO::isDown(BtnId id) const {
    return _btns[id].stable;
}

void InputIO::setRunLamp(bool on) {
    uint8_t lvl = (on ^ LAMP_ACTIVE_LOW) ? HIGH : LOW;
    digitalWrite(PIN_LAMP_RUN, lvl);
}

void InputIO::setAlarmLamp(bool on) {
    uint8_t lvl = (on ^ LAMP_ACTIVE_LOW) ? HIGH : LOW;
    digitalWrite(PIN_LAMP_ALM, lvl);
}

void InputIO::startTone(uint16_t freq, uint16_t durMs, uint8_t count) {
    if (!gCfg.cfg.buzOn) return;
    _buzFreq  = freq;
    _buzCount = count;
    _buzHigh  = true;
    _buzOffMs = millis() + durMs;
    tone(PIN_BUZZER, freq);
}

void InputIO::beepClick() { startTone(2400, 22, 1); }
void InputIO::beepOk()    { startTone(2800, 45, 1); }
void InputIO::beepDone()  { startTone(3000, 80, 2); }
void InputIO::beepAlarm() { startTone(1600, 120, 3); }
