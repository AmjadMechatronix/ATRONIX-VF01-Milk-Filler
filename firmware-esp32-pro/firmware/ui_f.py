# شاشات التقارير وسجل الأحداث (V_REPORT, V_LOG) — تُحمَّل عند الحاجة فقط
import sys, gc
import ui_screens as U
from ui_set import S, frame, foot, row_bi, hdr_bi, is_ar, vscroll, go, V_MENU, V_REPORT, V_LOG

VIS = 5

def _get_data(app, is_rep):
    app._flush_logs()
    try:
        import ops_log
        if is_rep:
            return ops_log.shift_summary(app)
        return ops_log.read_events(25)
    finally:
        sys.modules.pop("ops_log", None)
        gc.collect()

def draw(app, v):
    frame(app)
    if v == V_REPORT:
        S["msg"] = 0
        _d_report(app)
    else:
        _d_logs(app)

def _d_report(app):
    s = _get_data(app, True)
    hdr_bi(app, "u_rep", "SHIFT REPORT", "Z-REPORT")
    rows = (
        ("u_rb", "BOTTLES", "%d" % s["bottles"]),
        ("u_rr", "REVENUE", app.fmt_num(s["revenue"])),
        ("u_ri", "MILK ADDED", "%.1f L" % s["day_in"]),
        ("u_rp", "POURED", "%.2f L" % s["poured_l"]),
        ("u_rh", "PUMP HOURS", "%.2f h" % s["pump_h"]),
        ("u_rc", "SINCE CIP", "%.1f L" % s["cip_l"]),
    )
    if S["ltop"] < 0:
        S["ltop"] = 0
    if S["fld"] < S["ltop"]:
        S["ltop"] = S["fld"]
    elif S["fld"] >= S["ltop"] + VIS:
        S["ltop"] = S["fld"] - VIS + 1
    top = S["ltop"]
    for r in range(min(VIS, len(rows) - top)):
        idx = top + r; y = 90 + r * 39
        ak, en, val = rows[idx]
        bg, rtl = row_bi(app, y, 35, ak, en, idx == S["fld"])
        col = U.COL_AMBER if (idx == 5 and app.cip_due()) else app.ui.T()["accent"]
        app.tft.txt(val, 34 if rtl else 438, y + 10, col, bg, 2, "L" if rtl else "R")
    vscroll(app, 90, 190, len(rows), VIS, top)
    if S["msg"] == 1:
        foot(app, "PRESS OK AGAIN TO RESET SHIFT!")
    elif app.role == 2:
        foot(app, "^v SCROLL  OK=Z-CLOSE  BACK=EXIT")
    else:
        foot(app, "^v SCROLL  BACK=EXIT")

def _d_logs(app):
    evs = _get_data(app, False)
    hdr_bi(app, "u_log", "EVENT LOGS", "%d" % len(evs))
    if not evs:
        app.tft.txt("NO EVENTS YET", 240, 160, app.ui.T()["muted"], app.ui.T()["card"], 2, "C")
        foot(app, "BACK=EXIT"); return
    top = max(0, min(len(evs) - 1, S["ltop"]))
    S["ltop"] = top
    for r in range(min(VIS, len(evs) - top)):
        ev = evs[top + r]; y = 90 + r * 39
        bg, _ = row_bi(app, y, 35, None, "%s: %s" % (ev["t"], ev["m"][:10]), False)
        col = U.COL_RED if ev["t"] == "ALARM" else app.ui.T()["accent"]
        app.tft.txt(ev["v"], 438, y + 10, col, bg, 2, "R")
    vscroll(app, 90, 190, len(evs), VIS, top)
    foot(app, "^v SCROLL  BACK=EXIT")

def buttons(app, now):
    if app.b_back.pressed:
        go(app, V_MENU); return
    if app.view == V_REPORT:
        if app.b_up.pressed:
            S["fld"] = (S["fld"] - 1) % 6; S["msg"] = 0; _d_report(app)
        elif app.b_down.pressed:
            S["fld"] = (S["fld"] + 1) % 6; S["msg"] = 0; _d_report(app)
        elif app.b_ok.pressed and app.role == 2:
            if S["msg"] == 1:
                app._queue_ev("Z_CLOSE", app.cfg["revenue"], "b=%d" % app.cfg["bottles"])
                app.cfg["bottles"] = 0; app.cfg["revenue"] = 0.0; app.cfg["day_in"] = 0.0
                app.cfg["vol_cnt"] = [0, 0, 0, 0, 0]; app.cfg["cust_cnt"] = 0; app.cfg["cust_ml"] = 0
                app.save_stats(force=True)
                S["msg"] = 0; _d_report(app)
            else:
                S["msg"] = 1
                foot(app, "PRESS OK AGAIN TO RESET SHIFT!")
    else:
        evs = _get_data(app, False)
        n = max(1, len(evs) - VIS + 1)
        if app.b_up.pressed and S["ltop"] > 0:
            S["ltop"] -= 1; _d_logs(app)
        elif app.b_down.pressed and S["ltop"] + 1 < n:
            S["ltop"] += 1; _d_logs(app)
