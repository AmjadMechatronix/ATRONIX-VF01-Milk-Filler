#include "ui_manager.h"
#include "tft_ili9488.h"
#include "config.h"
#include "pump_ctrl.h"
#include "input_io.h"
#include "fault_codes.h"

UIManager gUI;

static const ThemePalette THEMES[4] = {
    // 0: Ice (أبيض ثلجي احترافي)
    { rgb(244,247,251), rgb(15,23,42), rgb(255,255,255), rgb(30,41,59),
      rgb(255,255,255), rgb(203,213,225), rgb(224,242,254), rgb(2,132,199),
      rgb(15,23,42), rgb(2,132,199), rgb(100,116,139), rgb(241,245,249), rgb(255,255,255) },
    // 1: Mint (أخضر نعناعي)
    { rgb(236,253,245), rgb(6,78,59), rgb(255,255,255), rgb(6,95,70),
      rgb(255,255,255), rgb(167,243,208), rgb(209,250,229), rgb(5,150,105),
      rgb(6,78,59), rgb(5,150,105), rgb(71,85,105), rgb(236,253,245), rgb(255,255,255) },
    // 2: Royal (أزرق ملكي)
    { rgb(239,246,255), rgb(30,58,138), rgb(255,255,255), rgb(29,78,216),
      rgb(255,255,255), rgb(191,219,254), rgb(219,234,254), rgb(37,99,235),
      rgb(23,37,84), rgb(37,99,235), rgb(71,85,105), rgb(239,246,255), rgb(255,255,255) },
    // 3: Night (ليلي داكن)
    { rgb(10,16,30), rgb(17,26,46), rgb(255,255,255), rgb(30,41,64),
      rgb(22,32,52), rgb(44,58,84), rgb(12,52,78), rgb(56,189,248),
      rgb(241,245,249), rgb(56,189,248), rgb(148,163,184), rgb(15,23,42), rgb(240,249,255) }
};

constexpr uint32_t COL_GREEN = rgb(16, 185, 129);
constexpr uint32_t COL_RED   = rgb(220, 38, 38);
constexpr uint32_t COL_AMBER = rgb(245, 158, 11);
constexpr uint32_t COL_WHITE = rgb(255, 255, 255);

const ThemePalette& UIManager::theme() const {
    return THEMES[gCfg.cfg.theme % 4];
}

void UIManager::begin() {
    setView(V_CHOOSE);
}

void UIManager::setView(ViewState v) {
    _view = v;
    _stateMs = millis();
    _lastHdrSpd  = 255;
    _lastHdrTank = -1.0f;
    _lastPourPct = 255;

    const ThemePalette& th = theme();
    gTft.fillScreen(th.bg);
    drawHeader(true);

    switch (_view) {
        case V_CHOOSE:  drawChoose(true);  break;
        case V_KEYPAD:  drawKeypad(true);  break;
        case V_CONFIRM: drawConfirm();     break;
        case V_POUR:    drawPour(true);    break;
        case V_DONE:    drawDone();        break;
        case V_STOPPED: drawStopped();     break;
        case V_MANUAL:  drawManual(true);  break;
        case V_CIP:     drawCip(true);     break;
        case V_ALARM:   drawAlarm();       break;
        case V_MENU:    drawMenu(true);    break;
    }
}

void UIManager::drawHeader(bool force) {
    uint8_t spd = gPump.isRunning() ? gPump.currentSpeedPct() : gPump.readPotPct();
    float tank  = gCfg.cfg.tankL;
    if (!force && spd == _lastHdrSpd && fabsf(tank - _lastHdrTank) < 0.1f) return;

    _lastHdrSpd  = spd;
    _lastHdrTank = tank;

    const ThemePalette& th = theme();
    if (force) {
        gTft.fillRect(0, 0, TFT_W, 48, th.hdr);
        gTft.drawText(14, 14, "ATRONIX VF-01", th.hdrTxt, th.hdr, 2, true);
    }

    char buf[24];
    // Speed Pill
    gTft.fillRoundRect(226, 8, 108, 32, 6, th.hdrPill);
    snprintf(buf, sizeof(buf), "SPD:%3u%%", spd);
    gTft.drawTextCentered(280, 17, buf, th.hdrTxt, th.hdrPill, 2, true);

    // Tank Pill
    gTft.fillRoundRect(344, 8, 124, 32, 6, th.hdrPill);
    int t10 = (int)(tank * 10.0f + 0.5f);
    snprintf(buf, sizeof(buf), "TNK:%d.%dL", t10 / 10, t10 % 10);
    gTft.drawTextCentered(406, 17, buf, th.hdrTxt, th.hdrPill, 2, true);
}

void UIManager::drawFooter(const char* txt) {
    const ThemePalette& th = theme();
    gTft.fillRect(0, 294, TFT_W, 26, th.foot);
    gTft.drawHLine(0, 294, TFT_W, th.border);
    gTft.drawTextCentered(TFT_W / 2, 301, txt, th.muted, th.foot, 1, true);
}

void UIManager::drawChoose(bool full) {
    const ThemePalette& th = theme();
    const int16_t cardX[3] = { 10, 166, 322 };
    const int16_t cardY[2] = { 58, 176 };
    const int16_t cw = 148, ch = 108;

    for (int i = 0; i < 6; ++i) {
        int col = i % 3;
        int row = i / 3;
        int16_t x = cardX[col], y = cardY[row];
        bool sel = (i == _selCard);
        uint32_t bg = sel ? th.selBg : th.card;
        uint32_t br = sel ? th.selBorder : th.border;

        gTft.fillRoundRect(x, y, cw, ch, 10, bg);
        gTft.drawRoundRect(x, y, cw, ch, 10, br);
        if (sel) gTft.drawRoundRect(x + 1, y + 1, cw - 2, ch - 2, 9, br);

        char buf[16];
        if (i < 5) {
            snprintf(buf, sizeof(buf), "%u", gCfg.cfg.volumes[i]);
            gTft.drawTextCentered(x + cw / 2, y + 24, buf, th.text, bg, 3, true);
            gTft.drawTextCentered(x + cw / 2, y + 60, "mL", th.accent, bg, 2, true);
            int p10 = (int)(gCfg.cfg.prices[i] * 10.0f + 0.5f);
            snprintf(buf, sizeof(buf), "Price: %d.%d", p10 / 10, p10 % 10);
            gTft.drawTextCentered(x + cw / 2, y + 86, buf, th.muted, bg, 1, true);
        } else {
            gTft.drawTextCentered(x + cw / 2, y + 32, "CUSTOM", th.accent, bg, 2, true);
            gTft.drawTextCentered(x + cw / 2, y + 62, "KEYPAD", th.muted, bg, 2, true);
        }
    }
    if (full) {
        drawFooter("[OK] Start Fill   [ARROWS] Select   [BACK] Menu / Hold: Manual");
    }
}

void UIManager::drawKeypad(bool full) {
    const ThemePalette& th = theme();
    const char* keys[12] = {"1","2","3","4","5","6","7","8","9","DEL","0","OK"};
    for (int i = 0; i < 12; ++i) {
        int c = i % 3, r = i / 3;
        int16_t x = 14 + c * 80, y = 58 + r * 58;
        bool sel = (i == _kpIdx);
        uint32_t bg = sel ? th.selBg : th.card;
        uint32_t br = sel ? th.selBorder : th.border;
        gTft.fillRoundRect(x, y, 72, 52, 8, bg);
        gTft.drawRoundRect(x, y, 72, 52, 8, br);
        gTft.drawTextCentered(x + 36, y + 18, keys[i], th.text, bg, 2, true);
    }

    gTft.fillRoundRect(262, 58, 206, 224, 10, th.card);
    gTft.drawRoundRect(262, 58, 206, 224, 10, th.border);
    gTft.drawTextCentered(365, 82, "TARGET VOLUME", th.muted, th.card, 2, true);
    char buf[16];
    snprintf(buf, sizeof(buf), "%u mL", _customMl);
    gTft.drawTextCentered(365, 138, buf, th.accent, th.card, 3, true);
    gTft.drawTextCentered(365, 205, "Range: 50-5000", th.muted, th.card, 1, true);

    if (full) drawFooter("[OK] Press Key   [ARROWS] Move   [BACK] Cancel");
}

void UIManager::drawConfirm() {
    const ThemePalette& th = theme();
    gTft.fillRoundRect(40, 74, 400, 190, 12, th.card);
    gTft.drawRoundRect(40, 74, 400, 190, 12, th.selBorder);

    gTft.drawTextCentered(240, 96, "READY TO FILL", th.muted, th.card, 2, true);
    char buf[24];
    snprintf(buf, sizeof(buf), "%u mL", _targetMl);
    gTft.drawTextCentered(240, 140, buf, th.accent, th.card, 4, true);

    snprintf(buf, sizeof(buf), "Speed: %u%%", gPump.targetSpeedPct());
    gTft.drawTextCentered(240, 206, buf, th.text, th.card, 2, true);
    drawFooter("[OK] START PUMP   [BACK] Cancel");
}

void UIManager::drawPour(bool full) {
    const ThemePalette& th = theme();
    if (full) {
        // زجاجة الحليب
        gTft.fillRoundRect(36, 94, 90, 180, 16, th.card);
        gTft.drawRoundRect(36, 94, 90, 180, 16, th.border);
        gTft.fillRoundRect(58, 76, 46, 20, 6, th.border);

        // كرت البيانات
        gTft.fillRoundRect(144, 76, 322, 198, 12, th.card);
        gTft.drawRoundRect(144, 76, 322, 198, 12, th.border);
        gTft.drawText(162, 92, "FILLING IN PROGRESS", th.muted, th.card, 2, true);

        drawFooter("[BACK / OK] EMERGENCY STOP");
    }
    drawPourDynamic();
}

void UIManager::drawPourDynamic() {
    const ThemePalette& th = theme();
    uint8_t pct = (_targetMl > 0) ? (uint8_t)min(100UL, (uint32_t)(_dispensedMl * 100.0f / _targetMl)) : 0;

    char buf[28];
    if (pct != _lastPourPct) {
        _lastPourPct = pct;
        // تحديث مستوى الحليب داخل الزجاجة
        int16_t maxH = 164;
        int16_t fillH = (int16_t)((int32_t)maxH * pct / 100);
        int16_t emptyH = maxH - fillH;
        if (emptyH > 0) gTft.fillRect(42, 102, 78, emptyH, th.card);
        if (fillH > 0)  gTft.fillRect(42, 102 + emptyH, 78, fillH, COL_GREEN);

        // شريط التقدم
        gTft.fillRoundRect(160, 210, 290, 26, 6, th.bg);
        if (pct > 0) {
            int16_t pw = (int16_t)((int32_t)286 * pct / 100);
            if (pw > 4) gTft.fillRoundRect(162, 212, pw, 22, 5, COL_GREEN);
        }
        snprintf(buf, sizeof(buf), "%3u%%", pct);
        gTft.drawText(162, 130, buf, th.accent, th.card, 3, false);
    }

    snprintf(buf, sizeof(buf), "%4u / %4u mL", (uint16_t)_dispensedMl, _targetMl);
    gTft.drawText(162, 174, buf, th.text, th.card, 2, false);

    int fr10 = (int)(gPump.getFlowRateMlPerSec() * 10.0f);
    snprintf(buf, sizeof(buf), "Flow: %d.%d mL/s  ", fr10 / 10, fr10 % 10);
    gTft.drawText(162, 248, buf, th.muted, th.card, 2, false);
}

void UIManager::drawDone() {
    const ThemePalette& th = theme();
    gTft.fillRoundRect(50, 78, 380, 184, 12, th.card);
    gTft.drawRoundRect(50, 78, 380, 184, 12, COL_GREEN);
    gTft.drawTextCentered(240, 104, "FILL COMPLETE", COL_GREEN, th.card, 3, true);
    char buf[28];
    snprintf(buf, sizeof(buf), "%u mL  (#%lu)", (uint16_t)_dispensedMl, gCfg.stats.bottles);
    gTft.drawTextCentered(240, 168, buf, th.text, th.card, 2, true);
    drawFooter("Returning to main screen...");
}

void UIManager::drawStopped() {
    const ThemePalette& th = theme();
    gTft.fillRoundRect(50, 78, 380, 184, 12, th.card);
    gTft.drawRoundRect(50, 78, 380, 184, 12, COL_AMBER);
    gTft.drawTextCentered(240, 104, "STOPPED BY USER", COL_AMBER, th.card, 3, true);
    char buf[28];
    snprintf(buf, sizeof(buf), "Dispensed: %u mL", (uint16_t)_dispensedMl);
    gTft.drawTextCentered(240, 168, buf, th.text, th.card, 2, true);
    drawFooter("Press any key to continue");
}

void UIManager::drawManual(bool full) {
    const ThemePalette& th = theme();
    if (full) {
        gTft.fillRoundRect(50, 78, 380, 184, 12, th.card);
        gTft.drawRoundRect(50, 78, 380, 184, 12, th.selBorder);
        gTft.drawTextCentered(240, 104, "MANUAL JOG MODE", th.accent, th.card, 3, true);
        drawFooter("[HOLD OK] Run Pump   [BACK] Exit");
    }
    char buf[24];
    snprintf(buf, sizeof(buf), gPump.isRunning() ? "PUMP: RUNNING (%u%%)" : "PUMP: IDLE        ", gPump.currentSpeedPct());
    gTft.drawTextCentered(240, 168, buf, gPump.isRunning() ? COL_GREEN : th.muted, th.card, 2, false);
}

void UIManager::drawCip(bool full) {
    const ThemePalette& th = theme();
    if (full) {
        gTft.fillRoundRect(50, 78, 380, 184, 12, th.card);
        gTft.drawRoundRect(50, 78, 380, 184, 12, th.selBorder);
        gTft.drawTextCentered(240, 104, "CIP WASH ACTIVE", th.accent, th.card, 3, true);
        drawFooter("[BACK / OK] Stop CIP");
    }
    uint32_t elSec = (millis() - _stateMs) / 1000UL;
    uint32_t totSec = (uint32_t)gCfg.cfg.cipMin * 60UL;
    char buf[28];
    snprintf(buf, sizeof(buf), "Time: %lu / %lu s  ", elSec, totSec);
    gTft.drawTextCentered(240, 168, buf, th.text, th.card, 2, false);
}

void UIManager::drawAlarm() {
    const ThemePalette& th = theme();
    gTft.fillRoundRect(36, 70, 408, 200, 12, th.card);
    gTft.drawRoundRect(36, 70, 408, 200, 12, COL_RED);
    gTft.drawTextCentered(240, 96, "SAFETY ALARM", COL_RED, th.card, 3, true);
    gTft.drawTextCentered(240, 150, _alarmCode, COL_RED, th.card, 4, true);

    char msg[40];
    strncpy_P(msg, (PGM_P)FaultCode::describe(_alarmCode), sizeof(msg) - 1);
    msg[sizeof(msg) - 1] = '\0';
    gTft.drawTextCentered(240, 214, msg, th.text, th.card, 2, true);
    drawFooter("[OK / BACK] Acknowledge Alarm");
}

void UIManager::drawMenu(bool full) {
    const ThemePalette& th = theme();
    if (full) {
        gTft.fillRoundRect(20, 58, 440, 226, 10, th.card);
        gTft.drawRoundRect(20, 58, 440, 226, 10, th.border);
        drawFooter("[UP/DN] Select   [OK] Change   [BACK] Exit");
    }

    char items[7][36];
    snprintf(items[0], 36, "1. Start CIP Wash (%u min)", gCfg.cfg.cipMin);
    snprintf(items[1], 36, "2. Manual Pump Jog");
    snprintf(items[2], 36, "3. Meter: %s",
             gCfg.cfg.meterMode == 0 ? "SENSOR" : (gCfg.cfg.meterMode == 1 ? "TIME" : "AUTO"));
    snprintf(items[3], 36, "4. Flow Cal K: %u p/L", (uint16_t)gCfg.cfg.calK);
    snprintf(items[4], 36, "5. Theme: #%u", gCfg.cfg.theme + 1);
    snprintf(items[5], 36, "6. Buzzer: %s", gCfg.cfg.buzOn ? "ON" : "OFF");
    snprintf(items[6], 36, "7. Reset Stats (%lu btl)", gCfg.stats.bottles);

    for (int i = 0; i < 7; ++i) {
        int16_t y = 68 + i * 30;
        bool sel = (i == _menuIdx);
        uint32_t bg = sel ? th.selBg : th.card;
        gTft.fillRect(28, y, 424, 26, bg);
        gTft.drawText(38, y + 5, items[i], sel ? th.accent : th.text, bg, 2, true);
    }
}

void UIManager::triggerAlarm(const char* faultCode) {
    gPump.stop(true);
    gIO.setRunLamp(false);
    gIO.setAlarmLamp(true);
    gIO.beepAlarm();
    _alarmCode = faultCode;
    setView(V_ALARM);
}

void UIManager::startPour(uint16_t targetMl, int8_t presetIdx) {
    if (gPump.isTankLow() || gCfg.cfg.tankL <= 0.05f) {
        triggerAlarm(FaultCode::LOW_TANK);
        return;
    }
    if (!gPump.isBottlePresent()) {
        triggerAlarm(FaultCode::NO_BOTTLE);
        return;
    }

    _targetMl         = targetMl;
    _presetIdx        = presetIdx;
    _dispensedMl      = 0.0f;
    _pourStartMs      = millis();
    _lastTickMs       = _pourStartMs;
    _dryRunMs         = 0;
    _lastPulseAt      = 0;
    _usedTimeFallback = (gCfg.cfg.meterMode == METER_TIME);

    gPump.resetFlow();
    gIO.setAlarmLamp(false);
    gIO.setRunLamp(true);
    gIO.beepOk();
    gPump.setSpeedPct(gPump.targetSpeedPct());
    setView(V_POUR);
}

void UIManager::stopPour(bool completed) {
    gPump.stop(true);
    gIO.setRunLamp(false);

    if (completed) {
        gIO.beepDone();
        gCfg.stats.bottles++;
        if (_presetIdx >= 0 && _presetIdx < 5) {
            gCfg.stats.volCnt[_presetIdx]++;
            gCfg.stats.revenue += gCfg.cfg.prices[_presetIdx];
        } else {
            gCfg.stats.custCnt++;
            gCfg.stats.custMl += _targetMl;
        }
        gCfg.cfg.tankL = max(0.0f, gCfg.cfg.tankL - (_dispensedMl / 1000.0f));
        gCfg.saveConfig();
        gCfg.saveStats();
        setView(V_DONE);
    } else {
        gIO.beepClick();
        setView(V_STOPPED);
    }
}

void UIManager::update() {
    uint32_t now = millis();
    drawHeader(false);

    BtnEvent bBack  = gIO.poll(BTN_BACK);
    BtnEvent bUp    = gIO.poll(BTN_UP);
    BtnEvent bRight = gIO.poll(BTN_RIGHT);
    BtnEvent bDown  = gIO.poll(BTN_DOWN);
    BtnEvent bLeft  = gIO.poll(BTN_LEFT);
    BtnEvent bOk    = gIO.poll(BTN_OK);

    switch (_view) {
        case V_CHOOSE: {
            bool moved = false;
            if (bRight.pressed) { _selCard = (_selCard + 1) % 6; moved = true; }
            if (bLeft.pressed)  { _selCard = (_selCard + 5) % 6; moved = true; }
            if (bDown.pressed)  { _selCard = (_selCard + 3) % 6; moved = true; }
            if (bUp.pressed)    { _selCard = (_selCard + 3) % 6; moved = true; }
            if (moved) { gIO.beepClick(); drawChoose(false); }

            if (bOk.pressed) {
                if (_selCard < 5) {
                    _targetMl  = gCfg.cfg.volumes[_selCard];
                    _presetIdx = _selCard;
                    startPour(_targetMl, _presetIdx);
                } else {
                    _kpIdx = 0;
                    setView(V_KEYPAD);
                }
            } else if (bBack.held) {
                setView(V_MANUAL);
            } else if (bBack.pressed) {
                _menuIdx = 0;
                setView(V_MENU);
            }
            break;
        }

        case V_KEYPAD: {
            bool moved = false;
            if (bRight.pressed) { _kpIdx = (_kpIdx + 1) % 12; moved = true; }
            if (bLeft.pressed)  { _kpIdx = (_kpIdx + 11) % 12; moved = true; }
            if (bDown.pressed)  { _kpIdx = (_kpIdx + 3) % 12; moved = true; }
            if (bUp.pressed)    { _kpIdx = (_kpIdx + 9) % 12; moved = true; }
            if (moved) { gIO.beepClick(); drawKeypad(false); }

            if (bOk.pressed) {
                gIO.beepClick();
                if (_kpIdx == 9) { // DEL
                    _customMl /= 10;
                    drawKeypad(false);
                } else if (_kpIdx == 11) { // OK
                    _customMl = constrain(_customMl, (uint16_t)50, (uint16_t)5000);
                    _targetMl = _customMl;
                    _presetIdx = -1;
                    setView(V_CONFIRM);
                } else {
                    uint8_t d = (_kpIdx == 10) ? 0 : (_kpIdx + 1);
                    uint32_t nxt = (uint32_t)_customMl * 10UL + d;
                    if (nxt <= 5000UL) _customMl = (uint16_t)nxt;
                    drawKeypad(false);
                }
            } else if (bBack.pressed) {
                setView(V_CHOOSE);
            }
            break;
        }

        case V_CONFIRM: {
            if (bOk.pressed)   startPour(_targetMl, _presetIdx);
            if (bBack.pressed) setView(V_CHOOSE);
            break;
        }

        case V_POUR: {
            if (bBack.pressed || bOk.pressed) {
                stopPour(false);
                break;
            }
            if (gPump.isTankLow()) { triggerAlarm(FaultCode::LOW_TANK); break; }

            uint32_t dt = now - _lastTickMs;
            _lastTickMs = now;
            uint32_t pulses = gPump.getPulses();

            // تبديل تلقائي للزمن إذا لم يرسل الحساس نبضات خلال 1500ms
            if (gCfg.cfg.meterMode == METER_AUTO && !_usedTimeFallback &&
                (now - _pourStartMs) >= 1500UL && pulses < 5) {
                _usedTimeFallback = true;
            }

            if (_usedTimeFallback) {
                float spdRatio = (float)gPump.currentSpeedPct() / 100.0f;
                _dispensedMl += gCfg.cfg.tMlPerSec * spdRatio * ((float)dt / 1000.0f);
            } else {
                _dispensedMl = gPump.getDispensedMl(gCfg.cfg.calK);
                if (pulses > _lastPulseAt) {
                    _lastPulseAt = pulses;
                    _dryRunMs = 0;
                } else if ((now - _pourStartMs) > 6000UL) {
                    _dryRunMs += dt;
                    if (_dryRunMs >= 3500UL) {
                        triggerAlarm(FaultCode::DRY_RUN);
                        break;
                    }
                }
            }

            // تباطؤ ذكي عند الوصول لنسبة slowPct (90%)
            float prog = (_targetMl > 0) ? (_dispensedMl * 100.0f / _targetMl) : 100.0f;
            if (prog >= (float)gCfg.cfg.slowPct) {
                gPump.setSpeedPct(gCfg.cfg.slowSpd);
            } else {
                gPump.setSpeedPct(gPump.targetSpeedPct());
            }

            if (_dispensedMl + gCfg.cfg.compMl >= (float)_targetMl) {
                stopPour(true);
                break;
            }

            if ((now - _lastDynMs) >= 120UL) {
                _lastDynMs = now;
                drawPourDynamic();
            }
            break;
        }

        case V_DONE:
        case V_STOPPED: {
            if (bOk.pressed || bBack.pressed || (now - _stateMs) >= 3500UL) {
                setView(V_CHOOSE);
            }
            break;
        }

        case V_MANUAL: {
            if (bOk.isDown) {
                gPump.setSpeedPct(gPump.targetSpeedPct());
                gIO.setRunLamp(true);
            } else {
                gPump.stop(false);
                gIO.setRunLamp(false);
            }
            if ((now - _lastDynMs) >= 150UL) {
                _lastDynMs = now;
                drawManual(false);
            }
            if (bBack.pressed) {
                gPump.stop(false);
                gIO.setRunLamp(false);
                setView(V_CHOOSE);
            }
            break;
        }

        case V_CIP: {
            gPump.setSpeedPct(gCfg.cfg.cipSpd);
            gIO.setRunLamp(true);
            if ((now - _lastDynMs) >= 500UL) {
                _lastDynMs = now;
                drawCip(false);
            }
            uint32_t totMs = (uint32_t)gCfg.cfg.cipMin * 60000UL;
            if (bBack.pressed || bOk.pressed || (now - _stateMs) >= totMs) {
                gPump.stop(true);
                gIO.setRunLamp(false);
                setView(V_CHOOSE);
            }
            break;
        }

        case V_ALARM: {
            if (bOk.pressed || bBack.pressed) {
                gIO.setAlarmLamp(false);
                setView(V_CHOOSE);
            }
            break;
        }

        case V_MENU: {
            if (bDown.pressed) { _menuIdx = (_menuIdx + 1) % 7; gIO.beepClick(); drawMenu(false); }
            if (bUp.pressed)   { _menuIdx = (_menuIdx + 6) % 7; gIO.beepClick(); drawMenu(false); }
            if (bBack.pressed) { setView(V_CHOOSE); break; }

            if (bOk.pressed) {
                gIO.beepOk();
                switch (_menuIdx) {
                    case 0: setView(V_CIP); break;
                    case 1: setView(V_MANUAL); break;
                    case 2: gCfg.cfg.meterMode = (gCfg.cfg.meterMode + 1) % 3; gCfg.saveConfig(); drawMenu(false); break;
                    case 3: gCfg.cfg.calK += 10.0f; if (gCfg.cfg.calK > 600.0f) gCfg.cfg.calK = 350.0f; gCfg.saveConfig(); drawMenu(false); break;
                    case 4: gCfg.cfg.theme = (gCfg.cfg.theme + 1) % 4; gCfg.saveConfig(); setView(V_MENU); break;
                    case 5: gCfg.cfg.buzOn = !gCfg.cfg.buzOn; gCfg.saveConfig(); drawMenu(false); break;
                    case 6: gCfg.resetStats(); gCfg.saveStats(); drawMenu(false); break;
                }
            }
            break;
        }
    }
}
