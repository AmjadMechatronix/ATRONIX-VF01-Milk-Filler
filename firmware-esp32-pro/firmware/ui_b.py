# شاشات: قائمة العبوات، معايرة عبوة، معايرة المخصص (بسرعة ثابتة)
import time
import ui_screens as U
from tft_drv import BM
from ui_set import (S, frame, foot, line, line_bi, row_bi, ar_txt, go, MSG_MS,
                    V_MENU, V_CUPS, V_CUPCAL)

CAL_MAX_MS = 120000
FIELDS = (("u_fpt", "FAST PART %"), ("u_fsp", "FOAM SPEED %"), ("u_ftm", "FAST TIME s"), ("u_stm", "FOAM TIME s"))
CFIELDS = (("u_fpt", "FAST PART %"), ("u_fsp", "FOAM SPEED %"), ("u_trm", "TRIM %"), ("u_p2", "ADD 2ND BOTTLE"))

def draw(app, v):
    if v == V_CUPS:
        d_cups(app)
    else:
        d_cal(app)

def buttons(app, now):
    if app.view == V_CUPS:
        b_cups(app)
    else:
        b_cal(app, now)

def tick(app, now):
    if app.view != V_CUPCAL or time.ticks_diff(now, S["upd"]) < 100:
        return
    S["upd"] = now
    t = app.ui.T(); crd = t["card"]
    if S["ph"] == 0:
        sp = S["spd"] if (is_c() and S["pts"]) else max(20, app.live_speed)
        if sp != S["shown"]:
            S["shown"] = sp
            app.tft.num_box("%d%%" % sp, 250, 124, 190, t["text"], crd, "l", "R")
    elif S["ph"] == 1:
        el = time.ticks_diff(now, S["t0"])
        app.tft.num_box("%.1f" % (el / 1000), 250, 124, 190, U.COL_GREEN, crd, "l", "R")
        if el >= CAL_MAX_MS:
            app.pump_stop()
            S["ph"] = 0
            d_cal(app)
            line(app, "TIME LIMIT - TRY AGAIN", 250, U.COL_RED)

def d_cups(app):
    frame(app)
    for i in range(6):
        c_row(app, i)
    foot(app, "OK=CALIBRATE  < CLEAR" if app.role == 2 else "^v SELECT  OK=CALIBRATE")

def c_row(app, i):
    t = app.ui.T(); tft = app.tft
    y = 60 + i * 37
    bg, _ = row_bi(app, y, 33, None, None, i == S["csel"])
    if i == 5:
        ar_txt(app, "u_any", "ANY ML", 440, y + 8, t["text"], bg, 2, "R")
        c = app.cfg["cust"]
        if c:
            tft.txt("%d%% %dML/S" % (c[0], int(1e6 / max(1, c[2]))), 38, y + 8, U.COL_GREEN, bg, 2, "L")
        else:
            ar_txt(app, "u_ns", "NOT SET", 38, y + 8, U.COL_AMBER, bg, 2, "L")
        return
    vol = app.cfg["volumes"][i]
    app.ui.draw_volume(380, y + 9, vol, t["text"], t["muted"], bg, "s")
    e = app.cfg["cups"][i]
    if e and e[5] == vol:
        tft.txt("%d%% %.1f+%.1fs" % (e[0], e[1] / 1000, e[3] / 1000), 38, y + 8, U.COL_GREEN, bg, 2, "L")
    else:
        ar_txt(app, "u_ns", "NOT SET", 38, y + 8, U.COL_AMBER, bg, 2, "L")

def b_cups(app):
    if app.b_back.pressed:
        go(app, V_MENU); return
    o = S["csel"]
    if app.b_up.pressed:
        S["csel"] = (o - 1) % 6
    elif app.b_down.pressed:
        S["csel"] = (o + 1) % 6
    elif app.b_ok.pressed:
        S["ph"] = 0; S["pts"] = []; S["ref"] = 500; S["trim"] = 0
        app.set_view(V_CUPCAL); return
    elif app.b_left.pressed and app.role == 2:
        if o == 5:
            app.cfg["cust"] = []; app.save_verify("cust")
        elif app.cfg["cups"][o]:
            app.cfg["cups"][o] = []; app.save_verify("cups")
        c_row(app, o); return
    if S["csel"] != o:
        c_row(app, o); c_row(app, S["csel"])

def is_c():
    return S["csel"] == 5

def ratio(app):
    r1 = app.rate_ml_s(S["spd"]); r2 = app.rate_ml_s(S["ss"])
    return (r1 / r2) if (r1 > 0 and r2 > 0) else (S["spd"] / max(1, S["ss"]))

def recalc(app):
    T = S["T"]; p = S["p"] / 100.0
    S["t1"] = int(T * p)
    S["t2"] = int(T * (1.0 - p) * ratio(app))

def cust_ab():
    P = S["pts"]
    if len(P) >= 2 and abs(P[1][0] - P[0][0]) >= 100:
        v1, t1 = P[0]; v2, t2 = P[1]
        b = (t2 - t1) * 1000.0 / (v2 - v1)
        a = t1 - b * v1 / 1000.0
        if b > 0 and a + b * 0.05 > 0:
            return a, b
    v1, t1 = P[0]
    return 0.0, t1 * 1000.0 / v1

def n_fld():
    return (3 if len(S["pts"]) >= 2 else 4) if is_c() else 4

def cal_vol(app):
    return S["ref"] if is_c() else app.cfg["volumes"][S["csel"]]

def d_cal(app):
    t, crd = frame(app, U.COL_GREEN if S["ph"] == 1 else None)
    tft = app.tft
    app.ui.draw_volume(240, 66, cal_vol(app), t["text"], t["muted"], crd, "m")
    S["shown"] = -1; S["upd"] = 0
    ph = S["ph"]
    if ph == 0:
        tft.txt("SPEED", 40, 132, t["muted"], crd, 3, "L")
        if is_c():
            line(app, ("BOTTLE 2 - SAME SPEED" if S["pts"] else "< > = YOUR BOTTLE SIZE"), 190, t["text"])
        else:
            line_bi(app, "u_put", "PUT EMPTY BOTTLE", 190, t["text"])
        line_bi(app, "u_ok2", "OK = START   OK AGAIN = FULL", 222, t["accent"])
        foot(app, "OK START  BACK CANCEL")
    elif ph == 1:
        tft.txt("TIME s", 40, 132, t["muted"], crd, 3, "L")
        line(app, "PUMPING AT %d%%" % S["spd"], 190, U.COL_GREEN)
        line_bi(app, "u_full", "PRESS OK WHEN FULL", 222, U.COL_AMBER, 3)
        foot(app, "OK = FULL   BACK = STOP")
    elif ph == 2:
        if is_c():
            a, b = cust_ab()
            line(app, "%d PT  SPEED %d%%  %d ML/S" % (len(S["pts"]), S["spd"], int(1e6 / b)), 98, t["muted"])
        else:
            line(app, "SPEED %d%%   TOTAL %.1f s" % (S["spd"], S["T"] / 1000), 98, t["muted"])
        for i in range(n_fld()):
            f_row(app, i)
        foot(app, "^v ROW < > -/+ OK=SAVE")
    else:
        ok = S["ph"] == 3
        line_bi(app, "saved" if ok else "save_no", "SAVED OK" if ok else "SAVE FAILED", 150, U.COL_GREEN if ok else U.COL_RED, 3)
        if ok and "i_check" in BM:
            tft.draw_bm("i_check", 240, 190, U.COL_GREEN, crd, "C")

def f_row(app, i):
    t = app.ui.T()
    y = 122 + i * 40
    ak, en = (CFIELDS if is_c() else FIELDS)[i]
    bg, rtl = row_bi(app, y, 36, ak, en, i == S["fld"])
    if i == 0:
        s = "%d%%" % S["p"]
    elif i == 1:
        s = "%d%%" % S["ss"]
    elif is_c():
        if i == 3:
            app.tft.txt("OK", 34 if rtl else 440, y + 10, t["accent"], bg, 2, "L" if rtl else "R")
            return
        s = ("-%d%%" if S["trim"] < 0 else "%d%%") % abs(S["trim"])
    elif i == 2:
        s = "%.1f" % (S["t1"] / 1000)
    else:
        s = "%.1f" % (S["t2"] / 1000)
    app.tft.num_box(s, 34 if rtl else 300, y + 7, 140, t["accent"], bg, "m", "L" if rtl else "R")

def foam_default(app):
    return min(S["spd"], max(app.cfg["slow_min"], S["spd"] * app.cfg["slow_spd"] // 100))

def save_cal(app, now):
    i = S["csel"]
    if is_c():
        a, b = cust_ab()
        b = b * (1.0 + S["trim"] / 100.0)
        app.cfg["cust"] = [S["spd"], int(a), int(b), S["ss"], S["p"], int(ratio(app) * 1000)]
        key = "cust"
    else:
        app.cfg["cups"][i] = [S["spd"], max(100, S["t1"]), S["ss"], max(0, S["t2"]), S["p"],
                              app.cfg["volumes"][i]]
        key = "cups"
    S["ph"] = 3 if app.save_verify(key) else 4
    d_cal(app)
    S["back"] = time.ticks_add(now, MSG_MS)

def b_cal(app, now):
    ph = S["ph"]
    if ph >= 3:
        return
    if ph == 0:
        if app.b_back.pressed:
            app.set_view(V_CUPS)
        elif app.b_ok.pressed:
            if app._float_low() or app.cfg["tank_l"] <= 0:
                app.raise_alarm("low_tank", "refill_hint"); return
            if not (is_c() and S["pts"]):
                S["spd"] = max(20, min(100, app.live_speed))
            S["ph"] = 1
            d_cal(app)
            S["t0"] = time.ticks_ms()
            app.pump_fwd(S["spd"])
        elif is_c() and (app.b_right.pressed or app.b_left.pressed):
            S["ref"] = max(50, min(5000, S["ref"] + (50 if app.b_right.pressed else -50)))
            t = app.ui.T()
            app.tft.fill_rect(24, 62, 432, 28, t["card"])
            app.ui.draw_volume(240, 66, S["ref"], t["text"], t["muted"], t["card"], "m")
        return
    if ph == 1:
        if app.b_ok.pressed or app.b_back.pressed:
            app.pump_stop()
            T = time.ticks_diff(time.ticks_ms(), S["t0"])
            if app.b_back.pressed or T < 300:
                S["ph"] = 0; d_cal(app); return
            app.deduct_tank(cal_vol(app))
            app.save_stats(force=True)
            if is_c():
                if S["pts"] and abs(S["pts"][0][0] - S["ref"]) < 100:
                    S["ph"] = 2; d_cal(app)
                    line(app, "USE A DIFFERENT SIZE", 98, U.COL_RED)
                    return
                S["pts"].append((S["ref"], T))
                if len(S["pts"]) == 1:
                    S["p"] = 70; S["trim"] = 0; S["ss"] = foam_default(app)
            else:
                S["T"] = T; S["p"] = 70; S["ss"] = foam_default(app)
                recalc(app)
            S["fld"] = 0
            S["ph"] = 2
            d_cal(app)
        return
    if app.b_back.pressed:
        S["ph"] = 0; S["pts"] = []; d_cal(app); return
    if app.b_ok.pressed:
        if is_c() and S["fld"] == 3:
            S["ref"] = 1000 if S["ref"] <= 500 else 250
            S["ph"] = 0; d_cal(app); return
        save_cal(app, now)
        return
    o = S["fld"]; n = n_fld()
    if app.b_up.pressed or app.b_down.pressed:
        S["fld"] = (o + (1 if app.b_down.pressed else -1)) % n
        f_row(app, o); f_row(app, S["fld"]); return
    d = 1 if app.b_right.pressed else (-1 if app.b_left.pressed else 0)
    if not d:
        return
    if o == 0:
        S["p"] = max(50, min(100, S["p"] + 5 * d))
    elif o == 1:
        S["ss"] = max(10, min(S["spd"], S["ss"] + 5 * d))
    elif is_c():
        if o == 2:
            S["trim"] = max(-20, min(20, S["trim"] + d))
        f_row(app, o); return
    elif o == 2:
        S["t1"] = max(100, S["t1"] + 100 * d)
    else:
        S["t2"] = max(0, S["t2"] + 100 * d)
    if o <= 1 and not is_c():
        recalc(app)
        for i in range(4):
            f_row(app, i)
        return
    f_row(app, o)
