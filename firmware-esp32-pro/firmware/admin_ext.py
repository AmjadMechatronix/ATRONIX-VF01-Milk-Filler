# امتداد واجهة الإدارة: معايرة المضخة، تقارير Z-Report وCSV، مزامنة الوقت، ونسخ الإعدادات.
# يُحمَّل عند الطلب فقط لتقليل استهلاك الـ RAM أثناء طلبات /api/adm/info.
import gc
import sys
import json
import net_web
import fault_codes as F

IDLE = (0, 1, 2, 7, 24)


def _busy(app, send_json, cl):
    if app.view not in IDLE:
        send_json(cl, {"error": "busy", "msg": F.m("E-20")}, 409)
        return True
    return False


def _send_bytes(app, cl, raw):
    for i in range(0, len(raw), 512):
        net_web._sendall(cl, raw[i:i + 512])
        app.feed()


def _stream(app, cl, items):
    snd = net_web._sendall
    snd(cl, b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n{")
    first = True
    for k, v in items:
        snd(cl, ('%s"%s":' % ("" if first else ",", k)).encode())
        first = False
        if isinstance(v, list) and len(v) > 12:
            snd(cl, b"[")
            for i in range(0, len(v), 12):
                part = json.dumps(v[i:i + 12])
                snd(cl, (("," if i else "") + part[1:-1]).encode())
                app.feed()
            snd(cl, b"]")
        else:
            snd(cl, json.dumps(v).encode())
        gc.collect()
    snd(cl, b"}")


def _cal_run(app, cl, data, send_json, cfg):
    if _busy(app, send_json, cl):
        return
    if cfg["tank_l"] <= 0:
        send_json(cl, {"error": "tank_empty", "msg": F.m("E-25")}, 409)
        return
    app.cal_run(data.get("speed", 50), data.get("secs", 10), -1 if data.get("dir") == "rev" else 1)
    send_json(cl, {"ok": 1, "speed": app.fix_spd, "ms": app.run_ms})


def _cal_point(app, cl, data, send_json, cfg):
    r = app.last_run
    if not r or not r.get("fix") or r["t"] < 0.5:
        send_json(cl, {"error": "no_run", "msg": F.m("E-26")}, 400)
        return
    try:
        ml = float(data.get("actual_ml", 0))
        revs = float(data.get("revs", 0) or 0)
    except Exception:
        ml = 0
        revs = 0
    if ml <= 0:
        send_json(cl, {"error": "bad_value", "msg": F.m("E-40")}, 400)
        return
    spd = r["fix"]
    t = r["t"]
    tab = [e for e in cfg["spd_tab"] if e[0] != spd]
    tab.append([spd, ml / t, revs * 60.0 / t if revs > 0 else 0.0])
    cfg["spd_tab"] = tab
    if r["p"] >= 20:
        cfg["cal_k"] = r["p"] * 1000.0 / ml
    app.last_run = None
    app.normalize_cfg()
    app.save_cfg()
    app._queue_ev("CAL_PT", ml / t, "%d%%" % spd)
    app.save_stats(force=True)
    send_json(cl, {
        "ok": 1, "spd": spd, "ml_s": round(ml / t, 3),
        "rpm": round(revs * 60.0 / t, 1) if revs > 0 else 0, "t": round(t, 3),
        "spd_tab": cfg["spd_tab"],
    })


def _cal_del(app, cl, data, send_json, cfg):
    if data.get("all"):
        cfg["spd_tab"] = []
    else:
        s = int(data.get("spd", -1))
        cfg["spd_tab"] = [e for e in cfg["spd_tab"] if e[0] != s]
    app.save_cfg()
    send_json(cl, {"ok": 1, "spd_tab": cfg["spd_tab"]})


def _rate(app, cl, data, send_json, cfg):
    try:
        s = int(data.get("speed", 50))
    except Exception:
        s = 50
    send_json(cl, {"speed": s, "ml_s": round(app.rate_ml_s(s), 3), "rpm": app.rpm_at(s)})


def _time(app, cl, data, send_json, cfg):
    import time
    try:
        ts = int(data.get("ts", 0))
        if ts > 1600000000:
            up = max(0, time.ticks_diff(time.ticks_ms(), app.boot_ms) // 1000)
            app.time_offset = ts - up
            send_json(cl, {"ok": 1, "ts": app.now_ts()})
            return
    except Exception:
        pass
    send_json(cl, {"error": "bad_ts"}, 400)


def _report(app, cl, data, send_json, cfg):
    app._flush_logs()
    try:
        import ops_log
        sum_d = ops_log.shift_summary(app)
        evs = ops_log.read_events(40)
    finally:
        sys.modules.pop("ops_log", None)
        gc.collect()
    _stream(app, cl, (("summary", sum_d), ("events", evs)))


def _csv(app, cl, data, send_json, cfg):
    app._flush_logs()
    try:
        import ops_log
        body = ops_log.shift_csv(app).encode("utf-8")
    finally:
        sys.modules.pop("ops_log", None)
        gc.collect()
    net_web._sendall(cl, (
        "HTTP/1.1 200 OK\r\nContent-Type: text/csv; charset=utf-8\r\n"
        "Content-Disposition: attachment; filename=\"atronix_shift.csv\"\r\n"
        "Content-Length: %d\r\nConnection: close\r\n\r\n" % len(body)
    ).encode())
    _send_bytes(app, cl, body)


def _shift_close(app, cl, data, send_json, cfg):
    app._queue_ev("Z_CLOSE", cfg["revenue"], "b=%d" % cfg["bottles"])
    cfg["bottles"] = 0
    cfg["revenue"] = 0.0
    cfg["day_in"] = 0.0
    cfg["vol_cnt"] = [0, 0, 0, 0, 0]
    cfg["cust_cnt"] = 0
    cfg["cust_ml"] = 0
    app.save_stats(force=True)
    send_json(cl, {"ok": 1})


def _cfg_export(app, cl, data, send_json, cfg):
    safe = {k: cfg[k] for k in cfg if k not in ("admin_pin", "pin_w", "wifi_pass", "ap_pass")}
    body = json.dumps(safe).encode("utf-8")
    net_web._sendall(cl, (
        "HTTP/1.1 200 OK\r\nContent-Type: application/json; charset=utf-8\r\n"
        "Content-Disposition: attachment; filename=\"atronix_profile.json\"\r\n"
        "Content-Length: %d\r\nConnection: close\r\n\r\n" % len(body)
    ).encode())
    _send_bytes(app, cl, body)


def _cfg_import(app, cl, data, send_json, cfg):
    prof = data.get("profile")
    if not isinstance(prof, dict):
        send_json(cl, {"error": "bad_profile", "msg": F.m("E-41")}, 400)
        return
    for k in prof:
        if k not in ("admin_pin", "pin_w", "wifi_pass", "ap_pass", "bottles", "revenue",
                     "tank_l", "day_in", "vol_cnt", "cust_cnt", "cust_ml", "pump_s"):
            cfg[k] = prof[k]
    app.normalize_cfg()
    app.save_cfg()
    app.init_io()
    app.ui._th = None
    if app.view in IDLE:
        app.ui.hdr_dirty = True
        app.set_view(app.view if app.view != 24 else 0)
    send_json(cl, {"ok": 1})


ROUTES = {
    "cal_run": _cal_run, "cal_point": _cal_point, "cal_del": _cal_del, "rate": _rate,
    "time": _time, "report": _report, "csv": _csv, "shift_close": _shift_close,
    "cfg_export": _cfg_export, "cfg_import": _cfg_import,
}


def handle(app, cl, method, path, data, send_json):
    fn = ROUTES.get(path)
    if fn is None:
        send_json(cl, {"error": "not_found"}, 404)
        return
    fn(app, cl, data, send_json, app.cfg)
