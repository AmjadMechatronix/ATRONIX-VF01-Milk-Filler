#pragma once
#include <Arduino.h>

enum BtnId : uint8_t {
    BTN_BACK = 0,
    BTN_UP,
    BTN_RIGHT,
    BTN_DOWN,
    BTN_LEFT,
    BTN_OK,
    BTN_COUNT
};

struct BtnEvent {
    bool pressed;   // حدث ضغطة جديدة أو تكرار
    bool held;      // ضغط مطول (لأول مرة بعد 700ms)
    bool isDown;    // الحالة الحالية للزر
};

class InputIO {
public:
    void begin();
    void update();

    BtnEvent poll(BtnId id);
    bool isDown(BtnId id) const;

    void setRunLamp(bool on);
    void setAlarmLamp(bool on);

    // نغمات غير حاجبة (Non-blocking Buzzer)
    void beepClick();
    void beepOk();
    void beepDone();
    void beepAlarm();

private:
    struct BtnState {
        uint8_t  pin;
        bool     repeat;
        bool     stable;
        bool     lastRaw;
        uint32_t debounceMs;
        uint32_t downMs;
        uint32_t nextRepMs;
        bool     evPress;
        bool     evHold;
        bool     holdFired;
    };

    BtnState _btns[BTN_COUNT];
    uint32_t _buzOffMs = 0;
    uint8_t  _buzCount = 0;
    uint16_t _buzFreq  = 0;
    bool     _buzHigh  = false;
    void startTone(uint16_t freq, uint16_t durMs, uint8_t count = 1);
};

extern InputIO gIO;
