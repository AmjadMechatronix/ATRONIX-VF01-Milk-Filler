#include "config.h"
#include <EEPROM.h>

ConfigManager gCfg;

constexpr int EEPROM_CFG_ADDR   = 0;
constexpr int EEPROM_STATS_ADDR = 256;

uint16_t ConfigManager::calcCrc(const uint8_t* data, size_t len) {
    uint16_t crc = 0xFFFF;
    for (size_t i = 0; i < len; ++i) {
        crc ^= data[i];
        for (uint8_t b = 0; b < 8; ++b) {
            if (crc & 1) crc = (crc >> 1) ^ 0xA001;
            else         crc >>= 1;
        }
    }
    return crc;
}

void ConfigManager::resetDefaults() {
    memset(&cfg, 0, sizeof(cfg));
    cfg.magic      = CFG_MAGIC;
    cfg.schema     = CFG_SCHEMA;
    cfg.tankCapL   = 50.0f;
    cfg.tankL      = 40.0f;
    cfg.volumes[0] = 100;
    cfg.volumes[1] = 250;
    cfg.volumes[2] = 500;
    cfg.volumes[3] = 750;
    cfg.volumes[4] = 1000;
    cfg.prices[0]  = 1.0f;
    cfg.prices[1]  = 2.0f;
    cfg.prices[2]  = 4.0f;
    cfg.prices[3]  = 6.0f;
    cfg.prices[4]  = 8.0f;
    cfg.calK       = 450.0f;
    cfg.slowPct    = 90;
    cfg.compMl     = 0.0f;
    cfg.meterMode  = METER_AUTO;
    cfg.tMlPerSec  = 30.0f;
    cfg.tDeadPct   = 10.0f;
    cfg.spdMode    = 0; // مقاومة متغيرة
    cfg.spdFixed   = 60;
    cfg.slowSpd    = 45;
    cfg.slowMin    = 25;
    cfg.softMs     = 220;
    cfg.brakeMs    = 40;
    cfg.cipMin     = 20;
    cfg.cipSpd     = 100;
    cfg.cipIntL    = 0;
    cfg.theme      = 0;
    cfg.buzOn      = 1;
    cfg.floatEn    = 0;
    cfg.cupEn      = 0;
    strcpy(cfg.workerPin, "1111");
    strcpy(cfg.adminPin,  "4826");
}

void ConfigManager::resetStats() {
    memset(&stats, 0, sizeof(stats));
    stats.magic = CFG_MAGIC;
}

void ConfigManager::normalize() {
    cfg.tankCapL = constrain(cfg.tankCapL, 1.0f, 5000.0f);
    cfg.tankL    = constrain(cfg.tankL, 0.0f, cfg.tankCapL);
    for (int i = 0; i < 5; ++i) {
        cfg.volumes[i] = constrain(cfg.volumes[i], (uint16_t)50, (uint16_t)5000);
        if (cfg.prices[i] < 0.0f || isnan(cfg.prices[i])) cfg.prices[i] = 1.0f;
    }
    cfg.calK      = constrain(cfg.calK, 10.0f, 100000.0f);
    cfg.slowPct   = constrain(cfg.slowPct, (uint8_t)50, (uint8_t)98);
    cfg.compMl    = constrain(cfg.compMl, 0.0f, 200.0f);
    if (cfg.meterMode > METER_AUTO) cfg.meterMode = METER_AUTO;
    cfg.tMlPerSec = constrain(cfg.tMlPerSec, 1.0f, 1000.0f);
    cfg.tDeadPct  = constrain(cfg.tDeadPct, 0.0f, 60.0f);
    cfg.spdFixed  = constrain(cfg.spdFixed, (uint8_t)10, (uint8_t)100);
    cfg.slowSpd   = constrain(cfg.slowSpd, (uint8_t)15, (uint8_t)90);
    cfg.slowMin   = constrain(cfg.slowMin, (uint8_t)10, (uint8_t)60);
    cfg.softMs    = constrain(cfg.softMs, (uint16_t)0, (uint16_t)2000);
    cfg.brakeMs   = constrain(cfg.brakeMs, (uint16_t)0, (uint16_t)500);
    cfg.cipMin    = constrain(cfg.cipMin, (uint8_t)1, (uint8_t)60);
    cfg.cipSpd    = constrain(cfg.cipSpd, (uint8_t)20, (uint8_t)100);
    cfg.theme     = cfg.theme % 4;
}

void ConfigManager::load() {
    EEPROM.get(EEPROM_CFG_ADDR, cfg);
    uint16_t expectedCfgCrc = calcCrc(reinterpret_cast<const uint8_t*>(&cfg), sizeof(cfg) - sizeof(cfg.crc));
    if (cfg.magic != CFG_MAGIC || cfg.schema != CFG_SCHEMA || cfg.crc != expectedCfgCrc) {
        resetDefaults();
        saveConfig();
    } else {
        normalize();
    }

    EEPROM.get(EEPROM_STATS_ADDR, stats);
    uint16_t expectedStatCrc = calcCrc(reinterpret_cast<const uint8_t*>(&stats), sizeof(stats) - sizeof(stats.crc));
    if (stats.magic != CFG_MAGIC || stats.crc != expectedStatCrc) {
        resetStats();
        saveStats();
    }
}

void ConfigManager::saveConfig() {
    normalize();
    cfg.magic  = CFG_MAGIC;
    cfg.schema = CFG_SCHEMA;
    cfg.crc    = calcCrc(reinterpret_cast<const uint8_t*>(&cfg), sizeof(cfg) - sizeof(cfg.crc));
    EEPROM.put(EEPROM_CFG_ADDR, cfg);
}

void ConfigManager::saveStats() {
    stats.magic = CFG_MAGIC;
    stats.crc   = calcCrc(reinterpret_cast<const uint8_t*>(&stats), sizeof(stats) - sizeof(stats.crc));
    EEPROM.put(EEPROM_STATS_ADDR, stats);
}
