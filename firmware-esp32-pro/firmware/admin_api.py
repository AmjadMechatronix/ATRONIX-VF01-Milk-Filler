# واجهة الإدارة الأساسية: info، إعدادات، ألوان، فحص، وإعادة تشغيل (< 3.5 KB .mpy).
import gc
import os
import sys
import time
import json
import tft_drv
import net_web

IDLE = (0, 1, 2, 7, 24)
SET_KEYS = (
    "meter", "t_ml_s", "t_dead", "spd_mode", "spd_fixed", "slow_spd", "slow_min",
    "slow_pct", "soft_ms", "brake_ms", "head_k", "pot_lock",
    "volumes", "prices", "cur_key", "theme", "tank_cap", "tank_l", "cal_k",
    "l_price", "gap_s", "cip_min", "cip_spd", "cip_int_l", "portal",
    "ap_ssid", "ap_pass", "wdt_on", "buz_on", "pin_buz", "pin_float", "pin_cup",
    "lang", "saver_s", "pot_curve",
)
JSON_HEAD = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n"


def _hex(c):
    return "#%02x%02x%02x" % (c[0], c[1], c[2])


def _redraw(app):
    if app.view in IDLE:
        app.ui.hdr_dirty = True
        app.set_view(app.view if app.view != 24 else 0)


def _info(app, cl, data, send_json, cfg):
    gc.collect()
    th = app.ui.T()
    snd = net_web._sendall
    fs = os.statvfs("/")
    snd(cl, (JSON_HEAD + '{"theme":%d,"fs_free":%d,"mem":%d,' % (cfg["theme"], fs[0] * fs[3], gc.mem_free())).encode())
    snd(cl, ('"colors":%s,' % json.dumps({k: _hex(th[k]) for k in th})).encode())
    snd(cl, ('"custom":%s,' % json.dumps(list(cfg["colors"].keys()))).encode())
    snd(cl, ('"spd_tab":%s,' % json.dumps(cfg["spd_tab"])).encode())
    snd(cl, ('"net":%s,' % json.dumps({
        "mode": "sta" if net_web.wifi_connected() else net_web.net_mode,
        "ssid": cfg["wifi_ssid"], "ip": net_web.get_ip_str(), "rssi": net_web.get_rssi(),
    })).encode())
    snd(cl, ('"set":%s,' % json.dumps({k: cfg[k] for k in SET_KEYS if k in cfg})).encode())
    th = None
    gc.collect()
    app.feed()
    snd(cl, b'"labels":[')
    ks = sorted(k for k in tft_drv.BM if len(k) > 2 and not k.startswith("__"))
    buf = []; bl = 0; first = True
    for k in ks:
        b = tft_drv.BM[k]
        s = '%s[%s,%d,%d,%d]' % ("" if first else ",", json.dumps(k), b[0], b[1], 1 if isinstance(b[2], str) else 0)
        first = False
        buf.append(s); bl += len(s)
        if bl >= 420:
            snd(cl, "".join(buf).encode())
            buf = []; bl = 0; app.feed()
    if buf:
        snd(cl, "".join(buf).encode())
    ks = None; buf = None; gc.collect()
    snd(cl, b'],"files":[')
    first = True; buf = []; bl = 0
    for n in sorted(os.listdir()):
        try:
            st = os.stat(n)
            if st[0] & 0x8000:
                s = '%s[%s,%d]' % ("" if first else ",", json.dumps(n), st[6])
                first = False
                buf.append(s); bl += len(s)
                if bl >= 420:
                    snd(cl, "".join(buf).encode())
                    buf = []; bl = 0; app.feed()
        except Exception:
            pass
    if buf:
        snd(cl, "".join(buf).encode())
    snd(cl, b"]}")


def _set(app, cl, data, send_json, cfg):
    io_chg = any(k in data for k in ("pin_buz", "pin_float", "pin_cup"))
    net_chg = any(k in data for k in ("ap_ssid", "ap_pass"))
    stat_chg = "tank_l" in data
    old_ap = (cfg.get("ap_ssid"), cfg.get("ap_pass"))
    for k in SET_KEYS:
        if k in data:
            cfg[k] = data[k]
    if any(k != "theme" for k in data):
        app.normalize_cfg()
    else:
        cfg["theme"] = int(app._clamp(cfg.get("theme", 0), 0, 3, 0))
    app.save_cfg()
    if stat_chg:
        app.save_stats(force=True)
    if io_chg:
        app.init_io()
    if cfg["spd_mode"] == 1:
        app.live_speed = cfg["spd_fixed"]; app.spd_f = float(app.live_speed)
    if net_chg and (cfg.get("ap_ssid"), cfg.get("ap_pass")) != old_ap:
        app._apply_net_cfg()
        if net_web.net_mode == "ap":
            app.pending_ap = True
    send_json(cl, {"ok": 1})
    # كانت سبعة مفاتيح فقط تطلب إعادة الرسم من أصل 34 في SET_KEYS، فتغيير
    # اللغة أو شاشة التوفير أو إعدادات الغسيل يُحفظ ولا يظهر على الشاشة حتى
    # إعادة التشغيل — وهو ما يجعل الإعداد يبدو وهميًا. الآن أي حفظ يُطبَّق.
    # المستهلك في app_core لا يرسم إلا في شاشة خاملة، فلا يقطع تعبئة.
    if data:
        app.ui._th = None
        app.pending_redraw = True


def _colors(app, cl, data, send_json, cfg):
    if data.get("reset"):
        cfg["colors"] = {}
    else:
        cols = dict(cfg["colors"])
        th = app.ui.T()
        for k, v in (data.get("colors") or {}).items():
            if k in th and isinstance(v, str) and len(v) == 7 and v[0] == "#":
                try:
                    cols[k] = [int(v[1:3], 16), int(v[3:5], 16), int(v[5:7], 16)]
                except ValueError:
                    pass
        cfg["colors"] = cols
    app.normalize_cfg(); app.save_cfg()
    app.ui._th = None
    app.pending_redraw = True
    send_json(cl, {"ok": 1})


def _reboot(app, cl, data, send_json, cfg):
    send_json(cl, {"ok": 1})
    app.pending_reboot = time.ticks_add(time.ticks_ms(), 600)


def _test(app, cl, data, send_json, cfg):
    btn = [1 if b.is_held else 0 for b in app.btns]
    send_json(cl, {
        "pulses": app.pulse_count, "pot_raw": app.pot_raw, "speed": app.live_speed,
        "buttons": btn, "mem": gc.mem_free(), "tank_l": cfg["tank_l"],
        "view": app.view, "motor": app.motor_en.value(),
    })


def _file_del(app, cl, data, send_json, cfg):
    import admin_ota
    return admin_ota._file_del(app, cl, data, send_json, cfg)


def _file_put(app, cl, data, send_json, cfg):
    import admin_ota
    return admin_ota._file_put(app, cl, data, send_json, cfg)


ROUTES = {"info": _info, "set": _set, "colors": _colors, "reboot": _reboot, "test": _test}


def handle(app, cl, method, path, data, send_json):
    fn = ROUTES.get(path)
    if fn is not None:
        fn(app, cl, data, send_json, app.cfg)
        return
    mod = "admin_ota" if path.startswith(("label_", "file_")) else "admin_ext"
    try:
        m = __import__(mod)
        m.handle(app, cl, method, path, data, send_json)
    finally:
        sys.modules.pop(mod, None)
        gc.collect()
