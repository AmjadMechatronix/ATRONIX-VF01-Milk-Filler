# شاشة العدد والفارق الزمني: عدة عبوات متتالية أو تشغيل متواصل لخط إنتاج
import ui_screens as U
from ui_set import S, frame, foot, row_bi, ar_txt, line_bi, V_CHOOSE

LOOP_N = 100000

def fields(app):
    if app.sel_card == 5:
        return (("u_qty", "AMOUNT ML"), ("u_cnt", "COUNT"), ("u_gap", "GAP s"))
    return (("u_cnt", "COUNT"), ("u_gap", "GAP s"))

def vol(app):
    return S["qv"] if app.sel_card == 5 else app.cfg["volumes"][app.sel_card]

def draw(app, v):
    t, crd = frame(app, app.ui.T()["accent"])
    S["fld"] = 0
    S["qg"] = int(app.cfg["gap_s"])
    if app.sel_card == 5:
        k = app.kp_value()
        S["qv"] = k if 50 <= k <= 5000 else S["qv"]
    head(app)
    for i in range(len(fields(app))):
        q_row(app, i)
    total(app)
    foot(app, "^v ROW < > -/+ OK=START")

def head(app):
    t = app.ui.T(); crd = t["card"]
    app.tft.fill_rect(24, 62, 432, 28, crd)
    app.ui.draw_volume(240, 66, vol(app), t["text"], t["muted"], crd, "m")

def q_row(app, i):
    t = app.ui.T()
    y = 100 + i * 42
    ak, name = fields(app)[i]
    bg, rtl = row_bi(app, y, 38, ak, name, i == S["fld"])
    vx = 34 if rtl else 300
    al = "L" if rtl else "R"
    if name == "AMOUNT ML":
        s = "%d" % S["qv"]
    elif name == "COUNT":
        if S["qn"] == 0:
            app.tft.fill_rect(32 if rtl else 260, y + 6, 186, 26, bg)
            ar_txt(app, "u_non", "NON-STOP", 34 if rtl else 440, y + 11, U.COL_AMBER, bg, 2, al)
            return
        s = "%d" % S["qn"]
    else:
        s = "%d" % S["qg"]
    app.tft.num_box(s, vx, y + 8, 140, t["accent"], bg, "m", al)

def total(app):
    t = app.ui.T(); crd = t["card"]
    y = 238
    app.tft.fill_rect(24, y, 432, 40, crd)
    if S["qn"] == 0:
        ar_txt(app, "u_non", "LINE MODE: BACK = STOP", 240, y + 12, U.COL_AMBER, crd, 2, "C")
        return
    need_l = vol(app) * S["qn"] / 1000.0
    if need_l > app.cfg["tank_l"]:
        ar_txt(app, "u_batl", "TANK LOW (NEED %.1fL)" % need_l, 240, y + 12, U.COL_RED, crd, 2, "C")
        return
    app.tft.txt("TOTAL %.2f L" % need_l, 36, y + 12, t["text"], crd, 2, "L")
    app.ui.draw_price(370, y + 12, app.price_for(vol(app)) * S["qn"], t["accent"], crd)

def buttons(app, now):
    if app.b_back.pressed:
        app.set_view(V_CHOOSE); return
    names = fields(app); o = S["fld"]; n = len(names)
    if app.b_up.pressed or app.b_down.pressed:
        S["fld"] = (o + (1 if app.b_down.pressed else -1)) % n
        q_row(app, o); q_row(app, S["fld"]); return
    if app.b_ok.pressed:
        start(app); return
    d = 1 if app.b_right.pressed else (-1 if app.b_left.pressed else 0)
    if not d:
        return
    name = names[o][1]
    if name == "AMOUNT ML":
        S["qv"] = max(50, min(5000, S["qv"] + 50 * d)); head(app)
    elif name == "COUNT":
        S["qn"] = max(0, min(999, S["qn"] + d))
    else:
        S["qg"] = max(0, min(600, S["qg"] + d))
    q_row(app, o)
    total(app)

def start(app):
    n = S["qn"]
    app.target_ml = vol(app)
    if app._float_low() or (n > 0 and app.target_ml * n / 1000.0 > app.cfg["tank_l"]):
        app.raise_alarm("low_tank", "refill_hint"); return
    app.kp_pay = 0
    app.b_tot = n if n > 0 else LOOP_N
    app.b_done = 0
    app.b_gap = S["qg"] * 1000
    if app.cfg["gap_s"] != S["qg"]:
        app.cfg["gap_s"] = S["qg"]
        app.save_cfg()
    app.start_pour()
