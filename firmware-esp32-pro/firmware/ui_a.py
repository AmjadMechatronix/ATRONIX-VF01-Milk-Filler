# شاشات: رمز الدخول (4-8 خانات) وتغيير رمز المهندس
import time
import ui_screens as U
from ui_set import (S, frame, foot, line, line_bi, ar_txt, saved,
                    V_CHOOSE, V_PIN, V_MENU, V_ADMPIN)

LOCK_MS = 60000
MAX_FAIL = 5

def draw(app, v):
    if v == V_PIN:
        if not app.role:
            S["pmode"] = 0
        if not S["pmode"]:
            S["dig"] = [0, 0, 0, 0, -1, -1, -1, -1]; S["pos"] = 0
        S["msg"] = 2 if locked(app, S["last"]) else 0
        d_pin(app)
    elif v == V_ADMPIN:
        d_apin(app)

def buttons(app, now):
    v = app.view
    if v == V_PIN:
        b_pin(app, now)
    elif v == V_ADMPIN:
        b_apin(app, now)

def tick(app, now):
    if app.view == V_PIN and S["msg"] == 2:
        sec = max(0, time.ticks_diff(app.pin_lock, now) // 1000)
        if sec != S["shown"]:
            S["shown"] = sec
            if sec <= 0:
                app.pin_lock = 0; S["msg"] = 0
            pin_msg(app)

# ---------- رمز الدخول (يدعم 4–8 أرقام للعامل والمهندس) ----------
def locked(app, now):
    return app.pin_lock and time.ticks_diff(app.pin_lock, now) > 0

def d_pin(app):
    t, crd = frame(app)
    ar_txt(app, "pin_nw" if S["pmode"] else "pin_e",
           "NEW WORKER PIN" if S["pmode"] else "ENTER PIN", 240, 72, t["text"], crd, 3, "C")
    for i in range(4 if S["pmode"] else 8):
        pin_box(app, i)
    pin_msg(app)
    foot(app, "^v DIGIT  < > LEN(4-8)  OK")

def pin_box(app, i):
    t = app.ui.T(); crd = t["card"]; tft = app.tft
    cnt = 4 if S["pmode"] else 8
    x = (102 + i * 72) if cnt == 4 else (32 + i * 52)
    w = 60 if cnt == 4 else 46
    y = 122
    sel = (i == S["pos"])
    bg = t["sel_bg"] if sel else t["pill"]
    tft.card(x, y, w, 66, 8, bg, t["sel_border"] if sel else t["border"], None, 2, crd)
    v = S["dig"][i]
    if v < 0:
        tft.draw_num("-", x + w // 2, y + 19, t["muted"], bg, "m", "C")
    elif sel or S["pmode"]:
        tft.draw_num(str(v), x + w // 2, y + 19, t["text"], bg, "m", "C")
    else:
        tft.fill_circle(x + w // 2, y + 33, 6, t["muted"], bg)

MSGS = (
    ("", ""), ("", ""), ("", ""),
    ("saved", "SAVED OK"), ("save_no", "SAVE FAILED"),
    ("not_alw", "NOT ALLOWED"), ("pin_rng", "NEED 4-8 DIGITS"),
)

def pin_msg(app):
    m = S["msg"]
    if m == 1:
        line_bi(app, "pin_err", "WRONG PIN - %d LEFT" % (MAX_FAIL - app.pin_fail), 214, U.COL_RED)
    elif m == 2:
        sec = max(0, time.ticks_diff(app.pin_lock, time.ticks_ms()) // 1000)
        line_bi(app, "pin_lck", "LOCKED %d s" % sec, 214, U.COL_RED)
    else:
        ak, en = MSGS[m]
        line_bi(app, ak, en, 214, U.COL_GREEN if m == 3 else U.COL_RED)

def b_pin(app, now):
    if app.b_back.pressed:
        if S["pmode"]:
            S["pmode"] = 0; app.set_view(V_MENU)
        else:
            app.set_view(V_CHOOSE)
        return
    if locked(app, now) or S["back"]:
        return
    d = S["dig"]; p = S["pos"]
    mx = 3 if S["pmode"] else 7
    if app.b_up.pressed or app.b_down.pressed:
        sv = 1 if app.b_up.pressed else -1
        if p < 4:
            d[p] = (d[p] + sv) % 10
        else:
            d[p] = ((d[p] + 1 + sv) % 11) - 1
        pin_box(app, p); return
    np = p
    if app.b_right.pressed:
        np = min(mx, p + 1)
    elif app.b_left.pressed:
        np = max(0, p - 1)
    elif app.b_ok.pressed:
        if S["pmode"]:
            if p < 3:
                np = p + 1
            else:
                submit(app, now); return
        else:
            if p < 3:
                np = p + 1
            elif p >= 3 and (d[p] < 0 or p == 7 or d[p + 1] < 0):
                submit(app, now); return
            else:
                np = p + 1
    if np != p:
        S["pos"] = np
        pin_box(app, p); pin_box(app, np)

def submit(app, now):
    code = ""
    limit = 4 if S["pmode"] else 8
    for x in S["dig"][:limit]:
        if x < 0:
            break
        code += str(x)
    if S["pmode"]:
        if len(code) != 4 or code == app.cfg["admin_pin"]:
            S["msg"] = 5; pin_msg(app); return
        app.cfg["pin_w"] = code
        S["msg"] = 3 if app.save_verify("pin_w") else 4
        pin_msg(app)
        S["back"] = time.ticks_add(now, 1500)
        return
    if len(code) < 4 or any(x >= 0 for x in S["dig"][len(code):]):
        S["msg"] = 6; pin_msg(app); return
    role = 2 if code == app.cfg["admin_pin"] else (1 if code == app.cfg["pin_w"] else 0)
    if role:
        app.role = role; app.pin_fail = 0; S["msel"] = 0; S["mtop"] = 0
        app.set_view(V_MENU)
        return
    app.pin_fail += 1
    if app.pin_fail >= MAX_FAIL:
        app.pin_fail = 0
        app.pin_lock = time.ticks_add(now, LOCK_MS)
        S["msg"] = 2; S["shown"] = -1
    else:
        S["msg"] = 1
    S["dig"] = [0, 0, 0, 0, -1, -1, -1, -1]; S["pos"] = 0
    for i in range(8):
        pin_box(app, i)
    pin_msg(app)

# ---------- رمز المهندس (4 إلى 8 أرقام) ----------
def d_apin(app):
    t, crd = frame(app)
    ar_txt(app, "pin_na", "NEW ENGINEER PIN", 240, 72, t["text"], crd, 3, "C")
    for i in range(8):
        apin_box(app, i)
    S["msg"] = 0
    pin_msg(app)
    foot(app, "^v DIGIT  < > POS  OK=SAVE")

def apin_box(app, i):
    t = app.ui.T(); crd = t["card"]; tft = app.tft
    x = 32 + i * 52; y = 122
    sel = (i == S["pos"])
    bg = t["sel_bg"] if sel else t["pill"]
    tft.card(x, y, 46, 64, 8, bg, t["sel_border"] if sel else t["border"], None, 2, crd)
    v = S["apin"][i]
    s = "-" if v < 0 else str(v)
    tft.draw_num(s, x + 23, y + 18, t["muted"] if v < 0 else t["text"], bg, "m", "C")

def b_apin(app, now):
    if app.b_back.pressed:
        app.set_view(V_MENU); return
    if S["back"]:
        return
    d = S["apin"]; p = S["pos"]
    if app.b_up.pressed or app.b_down.pressed:
        step_v = 1 if app.b_up.pressed else -1
        if p < 4:
            d[p] = (d[p] + step_v) % 10
        else:
            d[p] = ((d[p] + 1 + step_v) % 11) - 1
        apin_box(app, p); return
    np = p
    if app.b_right.pressed:
        np = min(7, p + 1)
    elif app.b_left.pressed:
        np = max(0, p - 1)
    elif app.b_ok.pressed:
        code = ""
        for x in d:
            if x < 0:
                break
            code += str(x)
        if not (4 <= len(code) <= 8) or any(x >= 0 for x in d[len(code):]):
            S["msg"] = 6; pin_msg(app); return
        if code == app.cfg["pin_w"]:
            S["msg"] = 5; pin_msg(app); return
        app.cfg["admin_pin"] = code
        S["msg"] = 3 if app.save_verify("admin_pin") else 4
        pin_msg(app)
        S["back"] = time.ticks_add(now, 1500)
        return
    if np != p:
        S["pos"] = np
        apin_box(app, p); apin_box(app, np)
