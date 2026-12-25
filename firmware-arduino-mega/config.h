#pragma once
#include <Arduino.h>

constexpr char FW_VERSION[] = "7.2.0-MEGA";
constexpr uint16_t CFG_MAGIC  = 0xA7F1;
constexpr uint8_t  CFG_SCHEMA = 6;

enum MeterMode : uint8_t {
    METER_SENSOR = 0, // حساس التدفق YF-S201 فقط
    METER_TIME   = 1, // بالزمن وسرعة المضخة فقط
    METER_AUTO   = 2  // تلقائي: الحساس، وإن لم يرسل نبضات ينتقل للزمن
};

struct ConfigData {
    uint16_t magic;
    uint8_t  schema;
    float    tankCapL;       // سعة الخزان الكلية (لتر)
    float    tankL;          // الكمية الحالية في الخزان (لتر)
    uint16_t volumes[5];     // أحجام العبوات المسبقة (مل)
    float    prices[5];      // أسعار العبوات
    float    calK;           // معامل الفلوميتر (نبضة/لتر) الافتراضي 450.0
    uint8_t  slowPct;        // نسبة التباطؤ قبل الاكتمال (50-98%)
    float    compMl;         // تعويض التأخير (مل)
    uint8_t  meterMode;      // MeterMode
    float    tMlPerSec;      // معدل التدفق الزمني (مل/ث) عند 100%
    float    tDeadPct;       // المنطقة الميتة للمضخة (%)
    uint8_t  spdMode;        // 0 = مقاومة متغيرة، 1 = سرعة ثابتة
    uint8_t  spdFixed;       // السرعة الثابتة (%)
    uint8_t  slowSpd;        // سرعة التباطؤ (%)
    uint8_t  slowMin;        // أدنى سرعة للتباطؤ (%)
    uint16_t softMs;         // زمن الإقلاع الناعم (ms)
    uint16_t brakeMs;        // زمن الفرملة (ms)
    uint8_t  cipMin;         // مدة الغسيل (دقيقة)
    uint8_t  cipSpd;         // سرعة الغسيل (%)
    uint16_t cipIntL;        // تنبيه الغسيل كل X لتر (0 = معطّل)
    uint8_t  theme;          // الثيم (0..3)
    uint8_t  buzOn;          // تفعيل الطنان (0/1)
    uint8_t  floatEn;        // تفعيل حساس العوامة (0/1)
    uint8_t  cupEn;          // تفعيل حساس الكوب (0/1)
    char     workerPin[6];   // رمز العامل (4 أرقام)
    char     adminPin[6];    // رمز المهندس (4 أرقام)
    uint16_t crc;
};

struct StatsData {
    uint16_t magic;
    uint32_t bottles;
    uint32_t volCnt[5];
    uint32_t custCnt;
    uint32_t custMl;
    uint32_t pumpSec;
    float    revenue;
    float    dayIn;
    float    cipL;
    uint16_t crc;
};

class ConfigManager {
public:
    ConfigData cfg;
    StatsData  stats;

    void load();
    void saveConfig();
    void saveStats();
    void resetDefaults();
    void resetStats();
    void normalize();

private:
    static uint16_t calcCrc(const uint8_t* data, size_t len);
};

extern ConfigManager gCfg;
