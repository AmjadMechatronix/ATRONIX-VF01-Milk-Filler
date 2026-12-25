# القائمة المتدحرجة الشاملة: تُحمَّل عند فتح القائمة فقط وتُحذف فور الانتقال لأي شاشة أخرى.
from tft_drv import BM
from ui_set import (S, frame, foot, row_bi, hdr_bi, vscroll, go,
                    V_CHOOSE, V_INFO, V_PIN, V_CUPS, V_MILK, V_LPRICE, V_WASH,
                    V_LIST, V_VOLS, V_DIAG, V_WIFI, V_ADMPIN, V_LOG, V_REPORT)

VIS = 5

# الأيقونة يجب أن تكون رمزاً صغيراً (<= ارتفاع الصف)، لا صورة نص مثل lbl_tank / info_title
# وإلا طغت على اسم البند داخل الصف.
MENU = (
    ("m0", "CUP CALIBRATION", "i_drop"),       # 0
    ("m1", "ADD MILK", None),                  # 1
    ("m2", "DEVICE INFO", None),               # 2
    ("m3", "WASH (CIP)", None),                # 3
    ("m4", "SHIFT REPORT", "i_clock"),         # 4
    ("m5", "EVENT LOGS", None),                # 5
    ("m6", "VOLUMES & PRICES", None),          # 6
    ("m7", "LITER PRICE", None),               # 7
    ("m8", "SPEED & FOAM", "i_bolt"),          # 8
    ("m9", "METER & SENSOR", None),            # 9
    ("m10", "TANK & SYSTEM", None),            # 10
    ("m11", "WIFI & NETWORK", "i_wifi"),       # 11
    ("m12", "THEME & COLORS", None),           # 12
    ("m13", "DIAG & PUMP TEST", None),         # 13
    ("m14", "WORKER PIN", None),               # 14
    ("m15", "ENGINEER PIN", None),             # 15
)


def items(app):
    return tuple(range(len(MENU))) if app.role == 2 else (0, 1, 2, 3, 4)


def draw(app, v):
    S["msg"] = 0
    frame(app)
    its = items(app); n = len(its)
    S["msel"] = max(0, min(n - 1, S["msel"]))
    if S["msel"] < S["mtop"]:
        S["mtop"] = S["msel"]
    elif S["msel"] >= S["mtop"] + VIS:
        S["mtop"] = S["msel"] - VIS + 1
    m_hdr(app, n)
    m_list(app, its, n)
    foot(app, "^v MOVE  OK=OPEN  BACK=EXIT")


def m_hdr(app, n):
    hdr_bi(app, "menu_e" if app.role == 2 else "menu_w",
           "ENGINEER MENU" if app.role == 2 else "WORKER MENU",
           "%d/%d" % (S["msel"] + 1, n))


def m_list(app, its, n):
    top = S["mtop"]
    for r in range(min(VIS, n - top)):
        m_row(app, its, top + r, r)
    vscroll(app, 90, 190, n, VIS, top)


def m_row(app, its, idx, r):
    t = app.ui.T()
    y = 90 + r * 39
    ak, name, ic = MENU[its[idx]]
    bg, rtl = row_bi(app, y, 35, ak, name, idx == S["msel"])
    if ic and ic in BM and BM[ic][0] <= 30 and BM[ic][1] <= 35:
        app.tft.draw_bm(ic, 34 if rtl else 438, y + (35 - BM[ic][1]) // 2,
                        t["accent"], bg, "L" if rtl else "R")


def buttons(app, now):
    if app.b_back.pressed:
        app.set_view(V_CHOOSE); return
    its = items(app); n = len(its); o = S["msel"]; otop = S["mtop"]
    if app.b_up.pressed:
        S["msel"] = (o - 1) % n
    elif app.b_down.pressed:
        S["msel"] = (o + 1) % n
    elif app.b_ok.pressed:
        sel = its[o]
        if sel == 0:
            S["csel"] = 0; go(app, V_CUPS)
        elif sel == 1:
            S["add"] = 10; go(app, V_MILK)
        elif sel == 2:
            app.set_view(V_INFO)
        elif sel == 3:
            go(app, V_WASH)
        elif sel == 4:
            S["fld"] = 0; S["ltop"] = 0; go(app, V_REPORT)
        elif sel == 5:
            S["ltop"] = 0; go(app, V_LOG)
        elif sel == 6:
            S["fld"] = 0; S["ltop"] = 0; S["vcol"] = 0; go(app, V_VOLS)
        elif sel == 7:
            S["lp"] = float(app.cfg["l_price"]); go(app, V_LPRICE)
        elif sel in (8, 9, 10, 12):
            S["cat"] = {8: 0, 9: 1, 10: 2, 12: 3}[sel]
            S["lsel"] = 0; S["ltop"] = 0; S["lstep"] = 0; go(app, V_LIST)
        elif sel == 11:
            S["wsel"] = 0; S["wtop"] = 0; S["nets"] = []; go(app, V_WIFI)
        elif sel == 13:
            S["dmode"] = 0; S["fld"] = 0; S["ph"] = 0; go(app, V_DIAG)
        elif sel == 14:
            S["pmode"] = 1; S["dig"] = [0, 0, 0, 0, -1, -1, -1, -1]; S["pos"] = 0; app.set_view(V_PIN)
        else:
            cur = str(app.cfg["admin_pin"])
            S["apin"] = [int(cur[i]) if i < len(cur) else -1 for i in range(8)]
            S["pos"] = 0; app.set_view(V_ADMPIN)
        return
    if S["msel"] != o:
        m = S["msel"]
        if m < otop:
            S["mtop"] = m
        elif m >= otop + VIS:
            S["mtop"] = m - VIS + 1
        m_hdr(app, n)
        if S["mtop"] != otop:
            m_list(app, its, n)
        else:
            m_row(app, its, o, o - S["mtop"])
            m_row(app, its, m, m - S["mtop"])
