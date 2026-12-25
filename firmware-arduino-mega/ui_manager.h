#pragma once
#include <Arduino.h>

enum ViewState : uint8_t {
    V_CHOOSE = 0,
    V_KEYPAD,
    V_CONFIRM,
    V_POUR,
    V_DONE,
    V_STOPPED,
    V_MANUAL,
    V_CIP,
    V_ALARM,
    V_MENU
};

struct ThemePalette {
    uint32_t bg;
    uint32_t hdr;
    uint32_t hdrTxt;
    uint32_t hdrPill;
    uint32_t card;
    uint32_t border;
    uint32_t selBg;
    uint32_t selBorder;
    uint32_t text;
    uint32_t accent;
    uint32_t muted;
    uint32_t foot;
    uint32_t milk;
};

class UIManager {
public:
    void begin();
    void setView(ViewState v);
    ViewState view() const { return _view; }

    void update(); // معالجة الأزرار وتحديث الشاشة اللحظي

    // دوال مساعدة للإنذار
    void triggerAlarm(const char* faultCode);

private:
    void drawHeader(bool force = false);
    void drawFooter(const char* txt);
    void drawChoose(bool full);
    void drawKeypad(bool full);
    void drawConfirm();
    void drawPour(bool full);
    void drawPourDynamic();
    void drawDone();
    void drawStopped();
    void drawManual(bool full);
    void drawCip(bool full);
    void drawAlarm();
    void drawMenu(bool full);

    void startPour(uint16_t targetMl, int8_t presetIdx);
    void stopPour(bool completed);

    const ThemePalette& theme() const;

    ViewState   _view        = V_CHOOSE;
    int8_t      _selCard     = 2;     // الافتراضي 500 ml
    int8_t      _kpIdx       = 0;
    uint16_t    _customMl    = 500;
    uint16_t    _targetMl    = 500;
    int8_t      _presetIdx   = 2;
    int8_t      _menuIdx     = 0;
    const char* _alarmCode   = "E-00";

    // حالة التعبئة الحية
    float       _dispensedMl = 0.0f;
    uint32_t    _pourStartMs = 0;
    uint32_t    _lastTickMs  = 0;
    uint32_t    _stateMs     = 0;
    uint32_t    _dryRunMs    = 0;
    uint32_t    _lastPulseAt = 0;
    bool        _usedTimeFallback = false;

    // كاش لتحديث الشاشة بدون وميض
    uint8_t     _lastHdrSpd  = 255;
    float       _lastHdrTank = -1.0f;
    uint8_t     _lastPourPct = 255;
    uint32_t    _lastDynMs   = 0;
};

extern UIManager gUI;
