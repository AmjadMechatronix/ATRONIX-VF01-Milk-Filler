# شاشات: أحجام وأسعار العبوات والعملة + الفحص الحي ومعايرة جدول السرعات
import time, gc
import ui_screens as U
import net_web
from machine import Timer
from ui_set import (S, frame, foot, line, row_bi, hdr_bi, ar_txt, is_ar,
                    vscroll, step, go, V_MENU, V_LPRICE, V_VOLS, V_DIAG)

CUR_LIST = ("cur_yer", "cur_sar", "cur_aed", "cur_usd")
CUR_TXT  = ("YER", "SAR", "AED", "USD")
VIS = 5

def draw(app, v):
    if v == V_VOLS:
        d_vols(app)
    else:
        d_diag(app)

def buttons(app, now):
    if app.view == V_VOLS:
        b_vols(app, now)
    else:
        b_diag(app, now)

def tick(app, now):
    if app.view != V_DIAG:
        return
    if S["ph"] == 1:
        el = time.ticks_diff(now, S["t0"])
        tot = S["dsec"] * 1000
        if app.t_fired or el >= tot:
            _finish_motor_test(app, now)
            return
        if time.ticks_diff(now, S["upd"]) >= 120:
            S["upd"] = now
            _diag_run_update(app, el, tot)
    elif S["dmode"] == 0 and S["ph"] == 0 and time.ticks_diff(now, S["upd"]) >= 150:
        S["upd"] = now
        _diag_live_update(app)

# ============================================================================
# 1) الأحجام والأسعار اليدوية والعملة (V_VOLS)
# ============================================================================
def d_vols(app):
    frame(app)
    _v_hdr(app)
    _v_list(app)
    _v_foot(app)

def _v_hdr(app):
    ci = CUR_LIST.index(app.cfg["cur_key"]) if app.cfg["cur_key"] in CUR_LIST else 0
    hdr_bi(app, "u_vp", "VOLUMES & PRICES", "%s | %d/7" % (CUR_TXT[ci], S["fld"] + 1))

def _v_foot(app):
    f = S["fld"]
    if f < 5:
        col = "PRICE" if S["vcol"] else "VOL"
        foot(app, "< > EDIT %s  OK=SWITCH  BACK=SAVE" % col)
    elif f == 5:
        foot(app, "< > CHANGE CURRENCY  BACK=SAVE")
    else:
        foot(app, "OK=EDIT LITER PRICE  BACK=SAVE")

def _v_list(app):
    n = 7
    if S["fld"] < S["ltop"]:
        S["ltop"] = S["fld"]
    elif S["fld"] >= S["ltop"] + VIS:
        S["ltop"] = S["fld"] - VIS + 1
    top = S["ltop"]
    for r in range(min(VIS, n - top)):
        _v_row(app, top + r, r)
    vscroll(app, 90, 190, n, VIS, top)

def _v_row(app, idx, r):
    t = app.ui.T(); tft = app.tft
    y = 90 + r * 39
    sel = (idx == S["fld"])
    if idx < 5:
        bg, _ = row_bi(app, y, 35, None, "#%d" % (idx + 1), sel)
        v = app.cfg["volumes"][idx]
        p = app.cfg["prices"][idx]
        vc = t["accent"] if (sel and S["vcol"] == 0) else t["text"]
        pc = (t["muted"] if app.cfg["l_price"] > 0 else t["accent"]) if (sel and S["vcol"] == 1) else t["muted"]
        tft.txt("%d ML" % v, 210, y + 10, vc, bg, 2, "R")
        pt = ("AUTO %s" % app.fmt_num(p)) if app.cfg["l_price"] > 0 else app.fmt_num(p)
        tft.txt(pt, 438, y + 10, pc, bg, 2, "R")
    elif idx == 5:
        bg, rtl = row_bi(app, y, 35, "u_cur", "CURRENCY", sel)
        ci = CUR_LIST.index(app.cfg["cur_key"]) if app.cfg["cur_key"] in CUR_LIST else 0
        tft.txt(CUR_TXT[ci], 34 if rtl else 438, y + 10, t["accent"], bg, 2, "L" if rtl else "R")
    else:
        bg, rtl = row_bi(app, y, 35, "u_lp", "LITER PRICE", sel)
        lp = app.cfg["l_price"]
        tft.txt("OFF (MANUAL)" if lp <= 0 else app.fmt_num(lp), 34 if rtl else 438, y + 10, t["accent"], bg, 2, "L" if rtl else "R")

def b_vols(app, now):
    if app.b_back.pressed:
        app.normalize_cfg()
        app.save_verify("volumes")
        go(app, V_MENU); return
    o = S["fld"]; otop = S["ltop"]
    if app.b_up.pressed:
        S["fld"] = (o - 1) % 7
    elif app.b_down.pressed:
        S["fld"] = (o + 1) % 7
    if S["fld"] != o:
        f = S["fld"]
        if f < otop:
            S["ltop"] = f
        elif f >= otop + VIS:
            S["ltop"] = f - VIS + 1
        _v_hdr(app)
        if S["ltop"] != otop:
            _v_list(app)
        else:
            _v_row(app, o, o - S["ltop"])
            _v_row(app, f, f - S["ltop"])
        _v_foot(app)
        return
    if app.b_ok.pressed:
        if o < 5:
            S["vcol"] ^= 1
            _v_row(app, o, o - S["ltop"])
            _v_foot(app)
        elif o == 5:
            ci = CUR_LIST.index(app.cfg["cur_key"]) if app.cfg["cur_key"] in CUR_LIST else 0
            app.cfg["cur_key"] = CUR_LIST[(ci + 1) % len(CUR_LIST)]
            _v_hdr(app); _v_row(app, 5, 5 - S["ltop"])
        else:
            S["lp"] = float(app.cfg["l_price"]); go(app, V_LPRICE)
        return
    d = 1 if app.b_right.pressed else (-1 if app.b_left.pressed else 0)
    if not d:
        return
    if o < 5:
        if S["vcol"] == 0:
            app.cfg["volumes"][o] = max(50, min(5000, app.cfg["volumes"][o] + 50 * d))
            if app.cfg["l_price"] > 0:
                app.normalize_cfg()
        elif app.cfg["l_price"] <= 0:
            stp = 0.5 if app.cfg["prices"][o] < 10 else 1.0
            app.cfg["prices"][o] = round(max(0.0, min(1000000.0, app.cfg["prices"][o] + stp * d)), 2)
        _v_row(app, o, o - S["ltop"])
    elif o == 5:
        ci = CUR_LIST.index(app.cfg["cur_key"]) if app.cfg["cur_key"] in CUR_LIST else 0
        app.cfg["cur_key"] = CUR_LIST[(ci + d) % len(CUR_LIST)]
        _v_hdr(app); _v_row(app, 5, 5 - S["ltop"])

# ============================================================================
# 2) الفحص الحي، اختبار المضخة، ومعايرة جدول السرعات (V_DIAG)
# ============================================================================
DMODES = (("u_d0", "LIVE MONITOR"), ("u_d1", "PUMP & CAL"), ("u_d2", "SPEED TABLE"))
BTNS_L = ("BK", "UP", "RT", "DN", "LT", "OK")

def d_diag(app):
    frame(app, U.COL_GREEN if S["ph"] == 1 else None)
    S["upd"] = 0
    if S["ph"] == 1:
        _d_running(app)
        return
    if S["ph"] == 2:
        _d_cal_enter(app)
        return
    hdr_bi(app, "u_diag", "DIAGNOSTICS", DMODES[S["dmode"]][1])
    m = S["dmode"]
    n_rows = 1 if m == 0 else (5 if m == 1 else len(app.cfg["spd_tab"]) + 2)
    if S["fld"] >= n_rows:
        S["fld"] = 0
    _d_mode_row(app)
    if m == 0:
        _d_live_static(app)
        _diag_live_update(app)
        foot(app, "OK=ZERO PULSES  ^v=ROW  BACK=EXIT")
    elif m == 1:
        _d_pump_rows(app)
        foot(app, "^v ROW  < > CHANGE (5-100%)  OK=RUN")
    else:
        _d_tab_rows(app)
        foot(app, "^v ROW  < DEL  OK=CLEAR ALL")

def _d_mode_row(app):
    t = app.ui.T()
    ak, en = DMODES[S["dmode"]]
    bg, rtl = row_bi(app, 88, 34, ak, en, S["fld"] == 0, 436)
    app.tft.txt("< %s >" % en, 34 if rtl else 442, 97, t["accent"], bg, 2, "L" if rtl else "R")

def _d_live_static(app):
    t = app.ui.T(); crd = t["card"]; tft = app.tft
    tft.txt("POT ADC:", 26, 134, t["muted"], crd, 2, "L")
    tft.txt("FLOW PIN:", 26, 166, t["muted"], crd, 2, "L")
    tft.txt("BUTTONS:", 26, 198, t["muted"], crd, 2, "L")
    tft.txt("SYSTEM:", 26, 256, t["muted"], crd, 2, "L")

def _diag_live_update(app):
    t = app.ui.T(); crd = t["card"]; tft = app.tft
    tft.fill_rect(144, 132, 310, 22, crd)
    tft.txt("%d/4095 (%d%%)" % (app.pot_raw, app.live_speed), 146, 134, t["text"], crd, 2, "L")
    tft.fill_rect(144, 164, 310, 22, crd)
    fval = "OFF" if app.flow_pin is None else str(app.flow_pin.value())
    tft.txt("VAL=%s  PULSES=%d" % (fval, app.pulse_count), 146, 166, t["accent"], crd, 2, "L")
    for i, b in enumerate(app.btns):
        x = 146 + i * 51; y = 196
        on = b.is_held
        c = U.COL_GREEN if on else t["pill"]
        tft.fill_round_rect(x, y, 46, 26, 6, c, crd)
        tft.txt(BTNS_L[i], x + 23, y + 5, U.COL_WHITE if on else t["muted"], c, 2, "C")
    tft.fill_rect(120, 254, 334, 22, crd)
    tft.txt("MEM:%dKB  IP:%s" % (gc.mem_free() // 1024, net_web.get_ip_str()), 122, 256, t["muted"], crd, 2, "L")

PFIELDS = (("", "DIRECTION"), ("u_ws", "SPEED %"), ("u_wt", "TIME s"), ("u_drun", "START MOTOR TEST"))

def _d_pump_rows(app):
    for i in range(4):
        _d_pump_row(app, i)

def _d_pump_row(app, i):
    t = app.ui.T(); y = 128 + i * 38; sel = (S["fld"] == i + 1)
    ak, en = PFIELDS[i]
    bg, rtl = row_bi(app, y, 34, ak or None, en, sel, 436)
    ax = 34 if rtl else 442; al = "L" if rtl else "R"
    if i == 0:
        s = "FORWARD" if S["ddir"] > 0 else "REVERSE"
        col = U.COL_GREEN if S["ddir"] > 0 else U.COL_AMBER
        ar_txt(app, "o_fwd" if S["ddir"] > 0 else "o_rev", s, ax, y + 9, col, bg, 2, al)
        return
    elif i == 1:
        s = "%d%%" % S["dspd"]; col = t["accent"]
    elif i == 2:
        s = "%d s" % S["dsec"]; col = t["accent"]
    else:
        s = "RUN >"; col = U.COL_GREEN
    app.tft.txt(s, ax, y + 9, col, bg, 2, al)

def _d_running(app):
    hdr_bi(app, "u_drun", "MOTOR TEST RUNNING", "%d%%" % S["dspd"])
    line(app, "FORWARD" if S["ddir"] > 0 else "REVERSE", 104, U.COL_GREEN if S["ddir"] > 0 else U.COL_AMBER, 3)
    _diag_run_update(app, 0, S["dsec"] * 1000)
    foot(app, "BACK = EMERGENCY STOP")

def _diag_run_update(app, el, tot):
    t = app.ui.T(); crd = t["card"]
    app.tft.num_box("%.1f / %d s" % (el / 1000.0, S["dsec"]), 110, 150, 260, t["text"], crd, "l", "C")
    line(app, "PULSES: %d   EST: %d ML" % (app.pulse_count, int(app.run_ml())), 210, t["accent"], 2)

def _finish_motor_test(app, now):
    app.pump_stop()
    app.fix_spd = 0
    if S["ddir"] > 0:
        time.sleep_ms(180)
        ml = app.run_ml()
        app._remember_run(ml)
        app.deduct_tank(ml)
        app.save_stats(force=True)
        S["dml"] = round(max(0.5, ml), 1)
        S["ph"] = 2
        d_diag(app)
    else:
        S["ph"] = 0
        d_diag(app)

def _d_cal_enter(app):
    t = app.ui.T(); crd = t["card"]
    r = app.last_run or {"t": S["dsec"], "p": 0}
    hdr_bi(app, "u_dml", "SAVE SPEED POINT", "%d%%" % S["dspd"])
    line(app, "TIME: %.2fs   PULSES: %d" % (r["t"], r["p"]), 100, t["muted"], 2)
    ar_txt(app, "u_dml", "MEASURED ML:", 240, 140, t["text"], crd, 2, "C")
    app.tft.num_box("%.1f ML" % S["dml"], 110, 174, 260, t["accent"], crd, "l", "C")
    line(app, "RATE: %.2f ML/S" % (S["dml"] / max(0.1, r["t"])), 232, U.COL_GREEN, 2)
    foot(app, "^v +/-0.5  < > +/-10  OK=SAVE  BACK=SKIP")

def _d_tab_rows(app):
    tab = app.cfg["spd_tab"]; n = len(tab) + 1
    top = max(0, min(S["fld"] - 1, max(0, n - 4))) if S["fld"] > 0 else 0
    S["ltop"] = top
    for r in range(min(4, n - top)):
        idx = top + r; y = 128 + r * 38; sel = (S["fld"] == idx + 1)
        if idx < len(tab):
            e = tab[idx]
            bg, rtl = row_bi(app, y, 34, None, "SPD %d%%" % e[0], sel, 428)
            app.tft.txt("%.2f ML/S" % e[1], 438, y + 9, app.ui.T()["accent"], bg, 2, "R")
        else:
            bg, rtl = row_bi(app, y, 34, "u_dclr", "CLEAR ALL POINTS", sel, 428)
            app.tft.txt("(%d)" % len(tab), 34 if rtl else 438, y + 9, U.COL_RED, bg, 2, "L" if rtl else "R")
    vscroll(app, 128, 148, n, 4, top)

def b_diag(app, now):
    if S["ph"] == 1:
        if app.b_back.pressed or app.b_ok.pressed:
            app.pump_stop(); app.fix_spd = 0; S["ph"] = 0; d_diag(app)
        return
    if S["ph"] == 2:
        if app.b_back.pressed:
            app.fix_spd = 0; S["ph"] = 0; d_diag(app); return
        if app.b_ok.pressed:
            r = app.last_run
            t = r["t"] if r and r["t"] >= 0.5 else float(S["dsec"])
            old_rpm = 0.0
            for e in app.cfg["spd_tab"]:
                if e[0] == S["dspd"] and len(e) > 2:
                    old_rpm = e[2]
            tab = [e for e in app.cfg["spd_tab"] if e[0] != S["dspd"]]
            tab.append([S["dspd"], S["dml"] / t, old_rpm])
            app.cfg["spd_tab"] = tab
            if r and r["p"] >= 20:
                app.cfg["cal_k"] = r["p"] * 1000.0 / S["dml"]
            app.normalize_cfg()
            app.save_verify("spd_tab")
            app.fix_spd = 0; S["ph"] = 0; S["dmode"] = 2; S["fld"] = 1
            d_diag(app); return
        d = step(app, 0.5, 10.0)
        if d:
            S["dml"] = round(max(0.5, min(10000.0, S["dml"] + d)), 1)
            _d_cal_enter(app)
        return

    if app.b_back.pressed:
        app.pump_stop(); app.fix_spd = 0; go(app, V_MENU); return
    m = S["dmode"]
    n_rows = 1 if m == 0 else (5 if m == 1 else len(app.cfg["spd_tab"]) + 2)
    o = S["fld"]
    if app.b_up.pressed:
        S["fld"] = (o - 1) % n_rows
    elif app.b_down.pressed:
        S["fld"] = (o + 1) % n_rows
    if S["fld"] != o:
        if m == 1:
            _d_mode_row(app); _d_pump_rows(app)
        elif m == 2:
            _d_mode_row(app); _d_tab_rows(app)
        return

    if o == 0:
        d = 1 if app.b_right.pressed else (-1 if app.b_left.pressed else (1 if app.b_ok.pressed else 0))
        if d:
            S["dmode"] = (m + d) % 3; S["fld"] = 0; d_diag(app)
        return

    if m == 0:
        if app.b_ok.pressed:
            app.pulse_count = 0; _diag_live_update(app)
    elif m == 1:
        if o == 4 and app.b_ok.pressed:
            if app._float_low() or app.cfg["tank_l"] <= 0:
                app.raise_alarm("low_tank", "refill_hint"); return
            app.pump_stop(); app.pulse_count = 0
            app.meter_reset(1); app.auto_meter = False
            app.fix_spd = S["dspd"]; app.t_armed = True; app.t_fired = False
            if app.stop_tmr is not None:
                try:
                    app.stop_tmr.init(mode=Timer.ONE_SHOT, period=S["dsec"] * 1000, callback=app._tmr_isr)
                except Exception:
                    pass
            if S["ddir"] > 0:
                app.pump_fwd(S["dspd"])
            else:
                app.pump_rev(S["dspd"])
            S["t0"] = now; S["ph"] = 1; d_diag(app)
            return
        d = 1 if app.b_right.pressed else (-1 if app.b_left.pressed else 0)
        if d:
            if o == 1:
                S["ddir"] = -S["ddir"]
            elif o == 2:
                S["dspd"] = max(5, min(100, S["dspd"] + 5 * d))
            elif o == 3:
                S["dsec"] = max(1, min(55, S["dsec"] + d))
            _d_pump_row(app, o - 1)
    else:
        tab = app.cfg["spd_tab"]; idx = o - 1
        if idx < len(tab) and app.b_left.pressed:
            del tab[idx]; app.save_cfg(); S["fld"] = min(S["fld"], len(tab) + 1); d_diag(app)
        elif idx == len(tab) and app.b_ok.pressed:
            app.cfg["spd_tab"] = []; app.save_cfg(); S["fld"] = 0; d_diag(app)
