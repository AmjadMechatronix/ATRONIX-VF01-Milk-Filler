# توصيف فئات الإعدادات: تُحمَّل الفئة المطلوبة فقط عند فتحها وتُحذف من الذاكرة فوراً.


def cat(i):
    if i == 0:
        return ("c0", "SPEED & ANTI-FOAM", (
            ("E", "spd_mode", "SPEED SOURCE", "d_spdm", ("POT KNOB", "FIXED %"), ("o_pot", "o_fix")),
            ("N", "spd_fixed", "FIXED SPEED", "d_spdf", 20, 100, 1, 5, "%d%%"),
            ("E", "pot_lock", "KNOB LOCK", "d_plk", ("OFF", "LOCKED"), ("o_off", "o_on")),
            ("N", "soft_ms", "SOFT START ms", "d_sft", 0, 600, 20, 100, "%dms"),
            ("N", "brake_ms", "STOP BRAKE ms", "d_brk", 0, 150, 10, 40, "%dms"),
            ("N", "slow_pct", "SLOW AT %", "d_slwp", 50, 98, 1, 5, "%d%%"),
            ("N", "slow_spd", "SLOW FACTOR", "d_slws", 10, 100, 1, 5, "%d%%"),
            ("N", "slow_min", "SLOW MIN %", "d_slwm", 10, 100, 1, 5, "%d%%"),
            ("N", "head_k", "HEAD COMP %", "d_hdk", 0.0, 30.0, 0.5, 2.0, "%.1f%%"),
            ("N", "gap_s", "BATCH GAP s", "d_gaps", 0, 600, 1, 10, "%ds"),
        ))
    if i == 1:
        return ("c1", "METER & CALIBRATION", (
            ("E", "meter", "METER MODE", "d_mtr", ("SENSOR", "TIME ONLY", "AUTO"), ("o_sen", "o_tim", "o_aut")),
            ("N", "cal_k", "FLOW CAL_K", "d_calk", 1.0, 100000.0, 1.0, 10.0, "%.1f"),
            ("N", "t_ml_s", "TIME ML/S", "d_tmls", 0.5, 2000.0, 0.5, 5.0, "%.1f"),
            ("N", "t_dead", "DEAD ZONE %", "d_dead", 0.0, 60.0, 0.5, 5.0, "%.1f%%"),
            ("N", "comp_ml", "COMPENSATE", "d_comp", 0.0, 200.0, 0.5, 5.0, "%.1f"),
            ("A", "clr_pt", "CLEAR 2-PT TIME REF", "d_clrp"),
        ))
    if i == 2:
        return ("c2", "TANK & SYSTEM", (
            ("N", "tank_cap", "TANK CAP L", "d_tcap", 1.0, 5000.0, 1.0, 10.0, "%.1fL"),
            ("N", "tank_l", "CURRENT TANK", "d_tl", 0.0, 5000.0, 0.5, 5.0, "%.1fL"),
            ("E", "lang", "LANGUAGE", "d_lang", ("ARABIC", "ENGLISH"), ("o_ar", "o_en")),
            ("N", "saver_s", "SCREENSAVER s", "d_sav", 0, 1800, 15, 60, "%ds"),
            ("N", "cip_int_l", "CIP ALERT L", "d_cipl", 0, 5000, 10, 100, "%dL"),
            ("E", "buz_on", "BUZZER SOUND", "d_buz", ("OFF", "ON"), ("o_off", "o_on")),
            ("E", "wdt_on", "WATCHDOG WDT", "d_wdt", ("OFF", "ON"), ("o_off", "o_on")),
            ("N", "pin_buz", "BUZZER GPIO", "d_pbuz", -1, 33, 1, 4, "%d"),
            ("N", "pin_float", "FLOAT GPIO", "d_pflt", -1, 39, 1, 4, "%d"),
            ("N", "pin_cup", "CUP IR GPIO", "d_pcup", -1, 39, 1, 4, "%d"),
            ("A", "fill_full", "FILL TANK TO FULL", "d_full"),
            ("A", "rst_cnt", "RESET COUNTERS", "d_rst"),
            ("A", "reboot", "REBOOT DEVICE", "d_rbt"),
        ))
    return ("c3", "THEME & COLORS", (
        ("E", "theme", "THEME PRESET", "d_thm", ("SLATE", "MINT", "ROYAL", "DARK"), ("o_t0", "o_t1", "o_t2", "o_t3")),
        ("K", "ckey", "COLOR TARGET", "d_ckey"),
        ("C", 0, "RED (0-255)", "d_cr"),
        ("C", 1, "GREEN (0-255)", "d_cg"),
        ("C", 2, "BLUE (0-255)", "d_cb"),
        ("A", "rst_col", "RESET CUSTOM COLORS", "d_rcol"),
    ))
