#pragma once
#include <Arduino.h>

// ============================================================================
// رموز الأعطال الموحدة — ATRONIX VF-01 Pro
// ============================================================================
namespace FaultCode {
    constexpr const char* UNKNOWN   = "E-00";
    // سلامة (10-19)
    constexpr const char* LOW_TANK  = "E-10"; // الخزان فارغ أو تحت الحد
    constexpr const char* DRY_RUN   = "E-11"; // المضخة تدور بلا سائل
    constexpr const char* NO_BOTTLE = "E-12"; // لا عبوة تحت الفوهة
    // تشغيل (20-39)
    constexpr const char* BUSY      = "E-20"; // الجهاز مشغول الآن
    constexpr const char* TANK_EMPTY= "E-25"; // الخزان فارغ
    constexpr const char* NO_PULSES = "E-28"; // الحساس لم يرسل نبضات كافية
    // إعداد (40-59)
    constexpr const char* BAD_CFG   = "E-41"; // ملف إعدادات غير صالح
    constexpr const char* BAD_PIN   = "E-44"; // الرمز الحالي غير صحيح
    // تحذيرات غير مانعة (W-80+)
    constexpr const char* CIP_DUE   = "W-80"; // حان موعد الغسيل (CIP)
    constexpr const char* VOL_RANGE = "W-81"; // الكمية خارج المدى 50-5000 مل

    inline const __FlashStringHelper* describe(const char* code) {
        if (strcmp(code, LOW_TANK) == 0)   return F("Tank low / empty");
        if (strcmp(code, DRY_RUN) == 0)    return F("Dry run detected");
        if (strcmp(code, NO_BOTTLE) == 0)  return F("No bottle under nozzle");
        if (strcmp(code, BUSY) == 0)       return F("System busy");
        if (strcmp(code, TANK_EMPTY) == 0) return F("Tank empty");
        if (strcmp(code, NO_PULSES) == 0)  return F("Insufficient flow pulses");
        if (strcmp(code, BAD_CFG) == 0)    return F("Invalid EEPROM config");
        if (strcmp(code, BAD_PIN) == 0)    return F("Incorrect PIN");
        if (strcmp(code, CIP_DUE) == 0)    return F("CIP wash due");
        if (strcmp(code, VOL_RANGE) == 0)  return F("Volume out of 50-5000ml");
        return F("Unknown fault");
    }
}
