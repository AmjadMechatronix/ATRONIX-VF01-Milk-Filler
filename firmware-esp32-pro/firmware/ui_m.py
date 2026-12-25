# شاشات التشغيل الميداني: إضافة الحليب، سعر اللتر، والغسيل (CIP). تُحمَّل عند الحاجة فقط.
import time
import ui_screens as U
from tft_drv import BM
from ui_set import (S, frame, foot, line, line_bi, row_bi, ar_txt, step, saved,
                    V_MENU, V_MILK, V_LPRICE, V_WASH)

WF = (("u_wt", "TIME min"), ("u_ws", "SPEED %"))


def draw(app, v):
    if v == V_MILK:
        d_milk(app)
    elif v == V_LPRICE:
        d_lp(app)
    elif v == V_WASH:
        d_wash(app)


def buttons(app, now):
    v = app.view
    if v == V_MILK:
        b_milk(app, now)
    elif v == V_LPRICE:
        b_lp(app, now)
    elif v == V_WASH:
        b_wash(app)


def room(app):
    return max(0, int(app.cfg["tank_cap"] - app.cfg["tank_l"]))


def d_milk(app):
    t, crd = frame(app)
    tft = app.tft
    if "lbl_tank" in BM:
        tft.draw_bm("lbl_tank", 448, 70, t["text"], crd, "R")
    tft.draw_num("%.1f/%dL" % (app.cfg["tank_l"], int(app.cfg["tank_cap"])), 36, 70, t["muted"], crd, "m", "L")
    ar_txt(app, "u_add", "ADD", 40, 140, t["muted"], crd, 3, "L")
    S["add"] = max(0, min(room(app), S["add"]))
    milk_val(app)
    foot(app, "^v +/-1  < > +/-5  OK=ADD")


def milk_val(app):
    t = app.ui.T(); crd = t["card"]
    app.tft.num_box("%dL" % S["add"], 200, 134, 240, t["accent"], crd, "l", "R")
    line(app, "-> %.1f L" % min(app.cfg["tank_cap"], app.cfg["tank_l"] + S["add"]), 200, t["muted"])


def b_milk(app, now):
    if S["back"]:
        return
    if app.b_back.pressed:
        app.set_view(V_MENU); return
    if app.b_ok.pressed:
        add = S["add"]
        if add <= 0:
            return
        c = app.cfg
        c["tank_l"] = round(min(c["tank_cap"], c["tank_l"] + add), 3)
        c["day_in"] = round(c["day_in"] + add, 1)
        app._queue_ev("MILK_ADD", add, "tft")
        ok = app.save_verify("tank_l")
        saved(app, ok, 240, now)
        return
    d = step(app, 1, 5)
    if d:
        S["add"] = max(0, min(room(app), S["add"] + d))
        milk_val(app)


def d_lp(app):
    t, crd = frame(app)
    ar_txt(app, "u_lp", "PRICE PER LITER", 240, 66, t["text"], crd, 2, "C")
    lp_val(app)
    foot(app, "^v +/-1  < > +/-10  OK=SAVE")


def lp_val(app):
    t = app.ui.T(); crd = t["card"]; tft = app.tft
    lp = S["lp"]
    tft.fill_rect(24, 88, 432, 36, crd)
    app.ui.draw_price(240, 92, lp, t["accent"], crd, "l")
    tft.fill_rect(24, 132, 432, 150, crd)
    if lp <= 0:
        ar_txt(app, "u_lp0", "0 = OFF (MANUAL PRICES)", 240, 170, U.COL_AMBER, crd, 2, "C")
        return
    for i in range(5):
        v = app.cfg["volumes"][i]
        tft.txt("%d ML  =  %s" % (v, app.fmt_num(round(lp * v / 1000.0, 2))), 240, 136 + i * 28, t["text"], crd, 2, "C")


def b_lp(app, now):
    if S["back"]:
        return
    if app.b_back.pressed:
        app.set_view(V_MENU); return
    if app.b_ok.pressed:
        app.cfg["l_price"] = S["lp"]
        app.normalize_cfg()
        app.save_cfg()
        saved(app, app.save_verify("prices"), 252, now)
        return
    d = step(app, 1, 10)
    if d:
        S["lp"] = max(0.0, min(1000000.0, S["lp"] + d))
        lp_val(app)


def d_wash(app):
    t, crd = frame(app, U.COL_CIP_2)
    ar_txt(app, "m3", "WASH (CIP)", 240, 68, t["text"], crd, 3, "C")
    S["wm"] = app.cfg["cip_min"]; S["ws"] = app.cfg["cip_spd"]; S["fld"] = 0
    w_row(app, 0); w_row(app, 1)
    line_bi(app, "u_wrun", "PUMP RUNS UNTIL TIME ENDS", 222, t["muted"])
    line_bi(app, "u_wbk", "BACK = STOP ANY TIME", 248, t["muted"])
    foot(app, "^v ROW  < > -/+  OK=START")


def w_row(app, i):
    t = app.ui.T()
    y = 108 + i * 50
    bg, rtl = row_bi(app, y, 42, WF[i][0], WF[i][1], i == S["fld"])
    app.tft.num_box(("%d" % S["wm"]) if i == 0 else ("%d%%" % S["ws"]),
                    34 if rtl else 300, y + 10, 140, t["accent"], bg, "m", "L" if rtl else "R")


def b_wash(app):
    if app.b_back.pressed:
        app.set_view(V_MENU); return
    o = S["fld"]
    if app.b_up.pressed or app.b_down.pressed:
        S["fld"] = 1 - o
        w_row(app, 0); w_row(app, 1); return
    if app.b_ok.pressed:
        c = app.cfg
        if c["cip_min"] != S["wm"] or c["cip_spd"] != S["ws"]:
            c["cip_min"] = S["wm"]; c["cip_spd"] = S["ws"]
            app.save_cfg()
        app.cip_begin()
        return
    d = 1 if app.b_right.pressed else (-1 if app.b_left.pressed else 0)
    if not d:
        return
    if o == 0:
        S["wm"] = max(1, min(60, S["wm"] + d))
    else:
        S["ws"] = max(20, min(100, S["ws"] + 5 * d))
    w_row(app, o)
