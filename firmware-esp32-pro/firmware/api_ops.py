# عمليات API غير الحرجة للوقت: تُحمَّل عند الطلب فقط ثم تُحذف من الذاكرة لتوفير RAM.
import time
import net_web
import app_core as A
import fault_codes as F


def handle(app, cl, method, path, data, send_json):
    if method != "POST":
        send_json(cl, {"error": "method"}, 405)
        return
    if path == "/api/tank":
        act = data.get("action")
        if act == "full":
            add = max(0.0, app.cfg["tank_cap"] - app.cfg["tank_l"])
            app.cfg["tank_l"] = app.cfg["tank_cap"]
            app.cfg["day_in"] = round(app.cfg["day_in"] + add, 1)
            app._queue_ev("MILK_ADD", add, "full")
        elif act == "add":
            liters = app._clamp(data.get("liters", 10), 0.1, app.cfg["tank_cap"], 10.0)
            app.cfg["tank_l"] = min(app.cfg["tank_cap"], app.cfg["tank_l"] + liters)
            app.cfg["day_in"] = round(app.cfg["day_in"] + liters, 1)
            app._queue_ev("MILK_ADD", liters, "api")
        elif act == "set":
            app.cfg["tank_l"] = app._clamp(data.get("liters", app.cfg["tank_l"]), 0.0, app.cfg["tank_cap"], app.cfg["tank_l"])
        elif act == "cap":
            app.cfg["tank_cap"] = app._clamp(data.get("cap", app.cfg["tank_cap"]), 1.0, 5000.0, app.cfg["tank_cap"])
            app.normalize_cfg()
            app.save_cfg()
        else:
            send_json(cl, {"error": "invalid_tank_action"}, 400)
            return
        app.save_stats(force=True)
        if app.view in A.IDLE_VIEWS:
            app.ui.draw_tank_badge()
        send_json(cl, {"ok": 1})
        return
    if path == "/api/motor":
        act = data.get("action")
        if act == "stop":
            if app.view == A.V_POUR:
                app.abort_pour()
            elif app.view == A.V_MANUAL:
                app.manual_end()
            elif app.view == A.V_CIP:
                app.cip_end()
            else:
                app.pump_stop()
            send_json(cl, {"ok": 1})
            return
        if app.view not in A.IDLE_VIEWS and app.view != A.V_MANUAL:
            st = A.ST_NAMES[app.view] if app.view < len(A.ST_NAMES) else "إعدادات"
            send_json(cl, {"error": "busy", "msg": F.m("E-21") + " (" + st + ")"}, 409)
            return
        if act == "forward":
            if app.cfg["tank_l"] <= 0 or app._float_low():
                send_json(cl, {"error": "tank_empty", "msg": F.m("E-25")}, 409)
                return
            speed = app._clamp(data.get("speed", app.live_speed), 5, 100, app.live_speed)
            target = app._clamp(data.get("target_ml", 0), 0, 5000, 0)
            app.manual_begin(1, hold_mode=False, speed=speed, target_ml=target)
        elif act == "reverse":
            speed = app._clamp(data.get("speed", app.live_speed), 5, 100, app.live_speed)
            app.manual_begin(-1, hold_mode=False, speed=speed)
        else:
            send_json(cl, {"error": "invalid_motor_action"}, 400)
            return
        send_json(cl, {"ok": 1})
        return
    if path == "/api/cip":
        if bool(data.get("active")):
            if app.view not in A.IDLE_VIEWS:
                st = A.ST_NAMES[app.view] if app.view < len(A.ST_NAMES) else "إعدادات"
                send_json(cl, {"error": "busy", "msg": F.m("E-22") + " (" + st + ")"}, 409)
                return
            app.cip_begin()
        elif app.cip_active:
            app.cip_end()
        send_json(cl, {"ok": 1})
        return
    if path == "/api/alarm_ack":
        if app.view == A.V_ALARM:
            app.lamp_alm.value(0)
            app.set_view(A.V_CHOOSE)
        send_json(cl, {"ok": 1})
        return
    if path == "/api/settings":
        if "volumes" in data and isinstance(data["volumes"], list):
            app.cfg["volumes"] = data["volumes"]
        if "prices" in data and isinstance(data["prices"], list):
            app.cfg["prices"] = data["prices"]
        if data.get("cur_key") in A.CURRENCIES:
            app.cfg["cur_key"] = data["cur_key"]
        if "cal_k" in data:
            app.cfg["cal_k"] = app._clamp(data["cal_k"], 1.0, 100000.0, app.cfg["cal_k"])
        if "slow_pct" in data:
            app.cfg["slow_pct"] = data["slow_pct"]
        if data.get("reset_comp"):
            app.cfg["comp_ml"] = 0.0
        for k in ("meter", "t_ml_s", "t_dead"):
            if k in data:
                app.cfg[k] = data[k]
        if data.get("reset_cal_pt"):
            app.cfg["cal_pt"] = []
        app.normalize_cfg()
        app.save_cfg()
        if app.view in (A.V_CHOOSE, A.V_INFO, A.V_CONFIRM):
            app.set_view(app.view)
        send_json(cl, {"ok": 1})
        return
    if path == "/api/calibrate":
        r = app.last_run
        actual = app._clamp(data.get("actual_ml", 0), 0, 20000, 0)
        if not r or r["ml"] < 5:
            send_json(cl, {"error": "no_run", "msg": F.m("E-27")}, 400)
            return
        if actual < 5:
            send_json(cl, {"error": "bad_value", "msg": F.m("E-40")}, 400)
            return
        if r["src"] == A.METER_SENSOR:
            if r["p"] < 10:
                send_json(cl, {"error": "no_pulses", "msg": F.m("E-28")}, 400)
                return
            app.cfg["cal_k"] = r["p"] * 1000.0 / actual
            app.cfg["comp_ml"] = 0.0
            res = {"ok": 1, "mode": "sensor", "cal_k": round(app.cfg["cal_k"], 2)}
        else:
            if app.cfg["spd_tab"]:
                f = actual / r["ml"]
                for e in app.cfg["spd_tab"]:
                    e[1] = e[1] * f
                res = {"ok": 1, "mode": "time", "factor": round(f, 4)}
            else:
                res = app._cal_time(r["a"], r["t"], actual)
            if "error" in res:
                send_json(cl, res, 400)
                return
        app.last_run = None
        app.normalize_cfg()
        app.save_cfg()
        app._queue_ev("CAL", actual, res.get("mode", ""))
        app.save_stats(force=True)
        send_json(cl, res)
        return
    if path == "/api/theme":
        app.cfg["theme"] = int(app._clamp(data.get("theme", 0), 0, 3, 0))
        app.save_cfg()
        app.ui._th = None
        app.pending_redraw = True
        send_json(cl, {"ok": 1})
        return
    if path == "/api/reset_counters":
        app._queue_ev("Z_CLOSE", app.cfg["revenue"], "b=%d" % app.cfg["bottles"])
        app.cfg["bottles"] = 0
        app.cfg["revenue"] = 0.0
        app.cfg["day_in"] = 0.0
        app.cfg["vol_cnt"] = [0, 0, 0, 0, 0]
        app.cfg["cust_cnt"] = 0
        app.cfg["cust_ml"] = 0
        app.save_stats(force=True)
        if app.view == A.V_INFO:
            app.set_view(A.V_INFO)
        send_json(cl, {"ok": 1})
        return
    if path == "/api/pin":
        new = str(data.get("new", ""))
        if str(data.get("old", "")) != app.cfg["admin_pin"]:
            send_json(cl, {"error": "bad_old", "msg": F.m("E-44")}, 400)
            return
        if not (new.isdigit() and 4 <= len(new) <= 8) or new == app.cfg["pin_w"]:
            send_json(cl, {"error": "bad_new", "msg": F.m("E-45")}, 400)
            return
        app.cfg["admin_pin"] = new
        app.save_cfg()
        send_json(cl, {"ok": 1})
        return
    if path == "/api/wifi_save":
        ssid = str(data.get("ssid", "")).strip()[:64]
        if not ssid:
            send_json(cl, {"error": "empty_ssid", "msg": F.m("E-60")}, 400)
            return
        app.cfg["wifi_ssid"] = ssid
        app.cfg["wifi_pass"] = str(data.get("password", ""))[:64]
        app.save_cfg()
        app.pending_wifi_reconnect = True
        send_json(cl, {"ok": 1, "reconnecting": 1, "host": net_web.HOSTNAME + ".local"})
        return
    if path == "/api/wifi_forget":
        app.cfg["wifi_ssid"] = ""
        app.cfg["wifi_pass"] = ""
        app.save_cfg()
        app.pending_ap = True
        send_json(cl, {"ok": 1})
        return
    if path == "/api/wifi_retry":
        if str(app.cfg.get("wifi_ssid", "")).strip():
            app.pending_wifi_reconnect = True
            send_json(cl, {"ok": 1, "reconnecting": 1})
        else:
            app.pending_ap = True
            send_json(cl, {"ok": 1, "setup": 1})
        return
    send_json(cl, {"error": "not_found"}, 404)
