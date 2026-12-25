# محرك الإعدادات الوصفي (Schema-Driven Bilingual Settings Engine):
#   0 = SPEED & FOAM | 1 = METER & SENSOR | 2 = TANK & SYSTEM | 3 = THEME & COLORS
import gc
import sys
import time
import ui_screens as U
from tft_drv import rgb
from ui_set import S, frame, foot, row_bi, hdr_bi, ar_txt, is_ar, vscroll, go, V_MENU

VIS = 5
TKEYS = ("bg", "hdr", "hdr_txt", "hdr_pill", "hdr_dim", "hdr_acc", "card", "border", "shadow",
         "sel_bg", "sel_border", "text", "accent", "muted", "pill", "foot", "milk", "milk_hi")

def _cat():
    d = S.get("cat_d")
    c = S["cat"]
    if d is None or S.get("cat_id") != c:
        S["cat_d"] = None
        gc.collect()
        import ui_dcfg
        try:
            d = ui_dcfg.cat(c)
        finally:
            sys.modules.pop("ui_dcfg", None)
            gc.collect()
        S["cat_d"] = d; S["cat_id"] = c
    return d

def _items():
    return _cat()[2]

def draw(app, v):
    S["msg"] = 0
    S["cat_d"] = None
    _redraw_all(app)

def _redraw_all(app):
    frame(app)
    ar_c, title, its = _cat()
    n = len(its)
    S["lsel"] = max(0, min(n - 1, S["lsel"]))
    if S["lsel"] < S["ltop"]:
        S["ltop"] = S["lsel"]
    elif S["lsel"] >= S["ltop"] + VIS:
        S["ltop"] = S["lsel"] - VIS + 1
    _hdr(app, ar_c, title, n)
    _list(app, its, n)
    _foot(app, its[S["lsel"]])

def _hdr(app, ar_c, title, n):
    hdr_bi(app, ar_c, title, "%d/%d" % (S["lsel"] + 1, n))

def _foot(app, it):
    if it[0] in ("N", "C"):
        foot(app, "< > VALUE  OK=STEP(%s)  BACK=SAVE" % ("x10" if S["lstep"] else "x1"))
    elif it[0] == "A":
        foot(app, "^v MOVE  OK=EXECUTE  BACK=EXIT")
    else:
        foot(app, "^v MOVE  < > CHANGE  BACK=SAVE")

def _list(app, its, n):
    top = S["ltop"]
    for r in range(min(VIS, n - top)):
        _row(app, its, top + r, r)
    vscroll(app, 90, 190, n, VIS, top)

def _cur_rgb(app, key):
    c = app.ui.T()[key]
    return [c[0], c[1], c[2]]

def _val_info(app, it):
    k = it[0]
    if k == "E":
        idx = int(app.cfg.get(it[1], 0)) % len(it[4])
        ak = it[5][idx] if len(it) > 5 else None
        return ak, it[4][idx], app.ui.T()["accent"]
    if k == "N":
        v = app.cfg.get(it[1], it[4])
        if it[1] == "tank_l":
            v = min(v, app.cfg["tank_cap"])
        txt = "OFF" if (it[1].startswith("pin_") and v < 0) else (it[8] % v)
        return None, txt, app.ui.T()["accent"]
    if k == "K":
        tk = TKEYS[S["ckey"] % len(TKEYS)]
        return None, tk.upper(), app.ui.T()["accent"]
    if k == "C":
        tk = TKEYS[S["ckey"] % len(TKEYS)]
        return None, "%d" % _cur_rgb(app, tk)[it[1]], (U.COL_RED, U.COL_GREEN, app.ui.T()["accent"])[it[1]]
    return "u_run", "RUN >", U.COL_AMBER

def _row(app, its, idx, r):
    y = 90 + r * 39
    it = its[idx]
    bg, rtl = row_bi(app, y, 35, it[3], it[2], idx == S["lsel"])
    _draw_val(app, it, y, bg, rtl)

def _draw_val(app, it, y, bg, rtl=None):
    if rtl is None:
        rtl = is_ar(app)
    ak, s, col = _val_info(app, it)
    tft = app.tft
    vx = 34 if rtl else 256
    al = "L" if rtl else "R"
    ax = 34 if rtl else 438
    tft.fill_rect(vx - 4, y + 4, 180, 27, bg)
    if it[0] == "K":
        tk = TKEYS[S["ckey"] % len(TKEYS)]
        sw = app.ui.T()[tk]
        tft.fill_round_rect(176 if rtl else 262, y + 6, 30, 23, 6, sw, bg)
    ar_txt(app, ak, s, ax, y + 10, col, bg, 2, al)

def _apply_theme_live(app):
    app.ui._th = None
    app.ui.hdr_dirty = True
    app.ui.draw_header()
    t = app.ui.T(); tft = app.tft; bg = t["bg"]
    # تحديث هوامش الخلفية والبطاقة مباشرة لتجنّب وميض المسح الكامل للشاشة عند تقليب الثيم
    tft.fill_rect(0, U.HDR_H, U.W, 56 - U.HDR_H, bg)
    tft.fill_rect(0, 56, 12, U.FOOT_Y - 56, bg)
    tft.fill_rect(468, 56, 12, U.FOOT_Y - 56, bg)
    tft.fill_rect(0, 288, U.W, U.FOOT_Y - 288, bg)
    tft.card(12, 56, 456, 232, 18, t["card"], t["border"], t["shadow"], 2, bg)
    ar_c, title, its = _cat()
    n = len(its)
    _hdr(app, ar_c, title, n)
    _list(app, its, n)
    _foot(app, its[S["lsel"]])

def _save_and_refresh(app):
    app.normalize_cfg()
    app.save_cfg()
    app.save_stats(force=True)
    app.init_io()
    if app.cfg["spd_mode"] == 1:
        app.live_speed = app.cfg["spd_fixed"]
        app.spd_f = float(app.live_speed)
    app.ui.draw_speed_badge()
    app.ui.draw_tank_badge()

def _run_action(app, act, y, now):
    if act == "clr_pt":
        app.cfg["cal_pt"] = []
        app.save_cfg()
        msg = "CLEARED!"
    elif act == "fill_full":
        add = max(0.0, app.cfg["tank_cap"] - app.cfg["tank_l"])
        app.cfg["tank_l"] = app.cfg["tank_cap"]
        app.cfg["day_in"] = round(app.cfg["day_in"] + add, 1)
        app._queue_ev("MILK_ADD", add, "full")
        app.save_stats(force=True)
        app.ui.draw_tank_badge()
        msg = "FULL OK!"
    elif act == "rst_cnt":
        app._queue_ev("Z_CLOSE", app.cfg["revenue"], "b=%d" % app.cfg["bottles"])
        app.cfg["bottles"] = 0; app.cfg["revenue"] = 0.0; app.cfg["day_in"] = 0.0
        app.cfg["vol_cnt"] = [0, 0, 0, 0, 0]; app.cfg["cust_cnt"] = 0; app.cfg["cust_ml"] = 0
        app.save_stats(force=True)
        msg = "RESET OK!"
    elif act == "rst_col":
        app.cfg["colors"] = {}
        app.save_cfg()
        _apply_theme_live(app)
        return
    elif act == "reboot":
        _save_and_refresh(app)
        bg = app.ui.T()["sel_bg"]
        app.tft.fill_rect(34 if is_ar(app) else 256, y + 4, 180, 27, bg)
        app.tft.txt("REBOOT...", 34 if is_ar(app) else 438, y + 10, U.COL_RED, bg, 2, "L" if is_ar(app) else "R")
        app.pending_reboot = time.ticks_add(now, 350)
        return
    else:
        return
    bg = app.ui.T()["sel_bg"]
    rtl = is_ar(app)
    app.tft.fill_rect(34 if rtl else 256, y + 4, 180, 27, bg)
    app.tft.txt(msg, 34 if rtl else 438, y + 10, U.COL_GREEN, bg, 2, "L" if rtl else "R")

def buttons(app, now):
    its = _items(); n = len(its); o = S["lsel"]; otop = S["ltop"]
    if app.b_back.pressed:
        _save_and_refresh(app)
        go(app, V_MENU); return
    if app.b_up.pressed:
        S["lsel"] = (o - 1) % n
    elif app.b_down.pressed:
        S["lsel"] = (o + 1) % n
    if S["lsel"] != o:
        m = S["lsel"]
        if m < otop:
            S["ltop"] = m
        elif m >= otop + VIS:
            S["ltop"] = m - VIS + 1
        ar_c, title, _ = _cat()
        _hdr(app, ar_c, title, n)
        if S["ltop"] != otop:
            _list(app, its, n)
        else:
            _row(app, its, o, o - S["ltop"])
            _row(app, its, m, m - S["ltop"])
        _foot(app, its[m])
        return

    it = its[o]; k = it[0]
    y = 90 + (o - S["ltop"]) * 39
    bg = app.ui.T()["sel_bg"]

    if app.b_ok.pressed:
        if k in ("N", "C"):
            S["lstep"] ^= 1
            _foot(app, it)
        elif k == "A":
            _run_action(app, it[1], y, now)
        elif k == "E":
            _step_enum(app, it, 1, y, bg)
        elif k == "K":
            S["ckey"] = (S["ckey"] + 1) % len(TKEYS)
            _draw_val(app, it, y, bg)
            _refresh_rgb(app, its)
        return

    d = 1 if app.b_right.pressed else (-1 if app.b_left.pressed else 0)
    if not d:
        return
    if k == "E":
        _step_enum(app, it, d, y, bg)
    elif k == "N":
        key = it[1]
        hi = app.cfg["tank_cap"] if key == "tank_l" else it[5]
        stp = it[7] if S["lstep"] else it[6]
        val = max(it[4], min(hi, app.cfg.get(key, it[4]) + d * stp))
        app.cfg[key] = int(round(val)) if isinstance(it[4], int) else round(val, 2)
        if key == "tank_cap" and app.cfg["tank_l"] > app.cfg["tank_cap"]:
            app.cfg["tank_l"] = app.cfg["tank_cap"]
            top = S["ltop"]
            for idx in range(len(its)):
                if its[idx][1] == "tank_l" and top <= idx < top + VIS:
                    _row(app, its, idx, idx - top)
        _draw_val(app, it, y, bg)
    elif k == "K":
        S["ckey"] = (S["ckey"] + d) % len(TKEYS)
        _draw_val(app, it, y, bg)
        _refresh_rgb(app, its)
    elif k == "C":
        tk = TKEYS[S["ckey"] % len(TKEYS)]
        arr = _cur_rgb(app, tk)
        stp = 16 if S["lstep"] else 4
        arr[it[1]] = max(0, min(252, (arr[it[1]] + d * stp) & 0xFC))
        app.cfg["colors"][tk] = arr
        _apply_theme_live(app)

def _step_enum(app, it, d, y, bg):
    key = it[1]; n = len(it[4])
    if key in ("theme", "lang"):
        now = time.ticks_ms()
        if S["upd"] and time.ticks_diff(now, S["upd"]) < 350:
            return
    app.cfg[key] = (int(app.cfg.get(key, 0)) + d) % n
    if key == "theme":
        app.cfg["colors"] = {}
        _apply_theme_live(app)
        S["upd"] = time.ticks_ms()
    elif key == "lang":
        _redraw_all(app)
        S["upd"] = time.ticks_ms()
    else:
        _draw_val(app, it, y, bg)

def _refresh_rgb(app, its):
    top = S["ltop"]
    for idx in range(2, 5):
        if top <= idx < top + VIS:
            _row(app, its, idx, idx - top)
