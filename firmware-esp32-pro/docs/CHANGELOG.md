# سجل التحديثات والتوثيق — ATRONIX VF-01 Pro

يُحدَّث هذا الملف تلقائياً بعد كل تعديل عبر أداة `tools/atronox_sync.py` لتتبع التغييرات والرجوع لأي نسخة سابقة.

## 2026-12-04 04:54:43 | v7.1 — `v7.1`
- **الوصف:** ATRONIX VF-01 Pro v7.1: Flow-sensor-free time metering, POT->GPIO34, TFT cold-boot/20MHz fix, OK+BACK hard reset, UI rework (ui_menu/ui_dcfg split)

- app_core: PIN_FLOW disabled (-1) and POT moved to GPIO34 per wiring table; meter forced to TIME mode in default_cfg/normalize and in both pour paths; flow IRQ only registered when a pin exists.
- Screen: SPI 32MHz -> 20MHz, TFT held in reset during Wi-Fi bring-up (main.py), tft_drv.hw_init() re-initializes at 4MHz then restores full speed, INVOFF+NORON added; header, splash, screensaver, pour and result screens reworked.
- RAM: menu moved to ui_menu.py and settings schema to ui_dcfg.py, both loaded on demand and unloaded; theme LUT cache cleared on settings enter/exit.
- Safety: OK+BACK held 500ms stops the pump and performs a hard reset; boot-failure retry counter in RTC memory, cleared on a successful boot.
- Build: tools/atronox_sync.py now passes relative module names to mpy-cross, which removes the absolute build path embedded in every .mpy (~56 bytes each).

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>
- **إجمالي الملفات:** 84
- **ملفات مضافة (7):** `ATRONIX_Wiring_Table.xlsx`, `scratch/build_flash_v71.py`, `scratch/flash_v71.py`, `ui_dcfg.mpy`, `ui_dcfg.py`, `ui_menu.mpy`, `ui_menu.py`
- **ملفات معدّلة (39):** `.gitignore`, `admin_api.mpy`, `admin_ext.mpy`, `admin_ota.mpy`, `admin_ota.py`, `api_ops.mpy`, `app_core.mpy`, `app_core.py`, `ar_pack.bin`, `cfg_util.mpy`, `cfg_util.py`, `lb_cip_due.bin`, `lb_kp_rng.bin`, `lb_no_bot.bin`, `lb_u_wake.bin`, `main.py`, `net_setup.mpy`, `net_web.mpy`, `ops_log.mpy`, `tft_drv.mpy`

## 2026-11-26 07:40:30 | v7.0 — `v7.0`
- **الوصف:** ATRONIX VF-01 Pro v7.0.1: Fix theme switch OOM/flicker/IDF leak via _BMIdx, _ARIdx, ui_m split & deferred redraw
- **إجمالي الملفات:** 77
- **ملفات مضافة (2):** `ui_m.mpy`, `ui_m.py`
- **ملفات معدّلة (21):** `admin_api.mpy`, `admin_api.py`, `admin_ota.mpy`, `admin_ota.py`, `api_ops.mpy`, `api_ops.py`, `app_core.mpy`, `app_core.py`, `tft_drv.mpy`, `tft_drv.py`, `tools/atronox_sync.py`, `ui_a.mpy`, `ui_a.py`, `ui_d.mpy`, `ui_d.py`, `ui_idle.mpy`, `ui_idle.py`, `ui_screens.mpy`, `ui_screens.py`, `ui_set.mpy`

## 2026-11-26 07:14:47 | v7.0 — `v7.0`
- **الوصف:** ATRONIX VF-01 Pro v7.0 Enterprise: Full safety, physics, Z-Report, Arabic HMI, modular RAM & SHA-256 OTA
- **إجمالي الملفات:** 75
- **ملفات مضافة (17):** `admin_ext.mpy`, `admin_ext.py`, `admin_ota.mpy`, `admin_ota.py`, `api_ops.mpy`, `api_ops.py`, `ar_pack.bin`, `lb_cip_due.bin`, `lb_kp_rng.bin`, `lb_no_bot.bin`, `lb_u_wake.bin`, `ops_log.mpy`, `ops_log.py`, `ui_f.mpy`, `ui_f.py`, `ui_idle.mpy`, `ui_idle.py`
- **ملفات معدّلة (36):** `.gitignore`, `BRAND_IDENTITY.md`, `README.md`, `admin.html`, `admin.html.gz`, `admin_api.mpy`, `admin_api.py`, `app_core.mpy`, `app_core.py`, `cfg_util.mpy`, `cfg_util.py`, `main.py`, `net_setup.mpy`, `net_setup.py`, `net_web.mpy`, `net_web.py`, `tft_drv.mpy`, `tft_drv.py`, `tools/atronox_sync.py`, `tools/wifi_deploy.py`

## 2026-11-26 06:20:37 | v6.4 — `v6.4`
- **الوصف:** ATRONIX VF-01 Pro v6.4: Official identity + full TFT settings + Wi-Fi OTA
- **إجمالي الملفات:** 58
- **ملفات مضافة (58):** `.gitignore`, `BRAND_IDENTITY.md`, `GUIDE_AR.md`, `PROMPT_SmartMilk_Continue_AR.md`, `PROMPT_SmartMilk_Fix_Now_AR.md`, `PROMPT_SmartMilk_Production_AR.md`, `README.md`, `README_SmartMilk.md`, `README_SmartMilk_v6_1.md`, `README_v6_4.md`, `SmartMilk_Pro_v5.py`, `SmartMilk_v6_1_stable.py`, `admin.html`, `admin.html.gz`, `admin_api.mpy`, `admin_api.py`, `app_core.mpy`, `app_core.py`, `assets.bin`, `bottle_profiler.py`
