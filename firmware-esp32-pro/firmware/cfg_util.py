# دوال نادرة الاستخدام نُقلت من app_core لتوفير الذاكرة الدائمة.
# تُحمَّل عند الحاجة ثم تُحذف من الذاكرة.
import os
import json
import fault_codes as F
from app_core import (
    PIN_FLOW, METER_TIME, METER_AUTO, CURRENCIES, CFG_SCHEMA, DEFAULT_THEME, WIFI_FILE,
    CFG_FILE, STAT_FILE, STAT_KEYS,
)

def default_cfg():
    return {
        "tank_l": 40.0, "tank_cap": 50.0, "bottles": 0, "revenue": 0.0,
        "volumes": [100, 250, 500, 750, 1000], "prices": [1, 2, 4, 6, 8],
        "vol_cnt": [0, 0, 0, 0, 0], "cust_cnt": 0, "cust_ml": 0,
        "pump_s": 0, "cip_l": 0.0, "cip_int_l": 0,
        "cur_key": "cur_yer", "cal_k": 450.0, "slow_pct": 90, "comp_ml": 0.0,
        "theme": DEFAULT_THEME, "wifi_ssid": "", "wifi_pass": "",
        "ap_ssid": "ATRONIX-VF01", "ap_pass": "",
        "admin_pin": "4826", "schema": 3,
        "meter": METER_TIME if PIN_FLOW < 0 else METER_AUTO, "t_ml_s": 30.0, "t_dead": 10.0, "cal_pt": [],
        "spd_tab": [],
        "spd_mode": 0, "spd_fixed": 60,
        "slow_spd": 45, "slow_min": 25,
        "soft_ms": 220, "brake_ms": 40, "head_k": 0.0, "pot_lock": 0,
        "colors": {},
        "cups": [[], [], [], [], []], "pin_w": "1111", "day_in": 0.0,
        "l_price": 0, "cust": [], "gap_s": 3,
        "cip_min": 20, "cip_spd": 100, "portal": 1,
        "wdt_on": 1, "buz_on": 1, "pin_buz": pins.BUZZER, "pin_float": -1, "pin_cup": -1,
        "lang": 0, "saver_s": 120, "pot_curve": 0,
    }

def load_all(app):
    app.cfg = default_cfg()
    # from_tmp: انقطاع كهرباء بين حذف الملف وإعادة التسمية يترك النسخة في
    # .tmp فقط. القراءة منها تنقذ الإعدادات، لكن بلا إعادة كتابة يبقى الجهاز
    # يعمل من ملف مؤقت إلى الأبد — فيضيع عند أول حفظ لاحق يفشل.
    from_tmp = False
    for name in (CFG_FILE, CFG_FILE + ".tmp"):
        try:
            with open(name, "r") as f:
                app.cfg.update(json.load(f))
            from_tmp = name.endswith(".tmp")
            break
        except Exception:
            pass
    has_stats = False
    for name in (STAT_FILE, STAT_FILE + ".tmp"):
        try:
            with open(name, "r") as f:
                d = json.load(f)
            for k in STAT_KEYS:
                if k in d:
                    app.cfg[k] = d[k]
            has_stats = True
            from_tmp = from_tmp or name.endswith(".tmp")
            break
        except Exception:
            pass
    old_schema = int(app.cfg.get("schema", 0) or 0)
    # ترحيل 5 -> 6: الطنان كان بلا رجل لأن GPIO32 أخذتها SCK. نقل MISO إلى
    # رجل دخل-فقط حرّر GPIO22، فمن كان طنانه معطّلًا يأخذها تلقائيًا.
    if old_schema < 6 and int(app.cfg.get("pin_buz", -1)) < 0:
        app.cfg["pin_buz"] = pins.BUZZER
        print("cfg 5->6: الطنان على GPIO%d" % pins.BUZZER)
    apply_wifi_file(app)
    normalize(app)
    if from_tmp:
        print("cfg: استُرجع من ملف مؤقت — تُعاد الكتابة")
    if old_schema < CFG_SCHEMA:
        app.cfg["schema"] = CFG_SCHEMA
    app._apply_net_cfg()
    if not has_stats or old_schema < CFG_SCHEMA or from_tmp:
        app.save_cfg()
        app.save_stats(force=True)

# تُحسب من pins.py: لا قائمة ثانية تتخلّف عن الأولى.
import pins
USED_PINS = pins.used()

BANNED_PINS = pins.BANNED      # الشرح عند التعريف في pins.py

def _safe_gpio(val, allow_in_only=True, extra=()):
    try:
        p = int(val)
    except Exception:
        return -1
    if p < 0 or p > 39 or p in BANNED_PINS or (6 <= p <= 11):
        return -1
    # extra: أرجل مُسندة لهذه الوظيفة نفسها، فلا تُرفض لأنها "مستعملة".
    if p in USED_PINS and p not in extra:
        return -1
    if not allow_in_only and p >= 34:
        return -1
    return p

def normalize(app):
    c = app.cfg
    c["tank_cap"] = app._clamp(c.get("tank_cap", 50.0), 1.0, 5000.0, 50.0)
    c["tank_l"] = round(app._clamp(c.get("tank_l", 40.0), 0.0, c["tank_cap"], 40.0), 3)
    c["cal_k"] = app._clamp(c.get("cal_k", 450.0), 1.0, 100000.0, 450.0)
    c["slow_pct"] = int(app._clamp(c.get("slow_pct", 90), 50, 98, 90))
    c["comp_ml"] = round(app._clamp(c.get("comp_ml", 0.0), 0.0, 200.0, 0.0), 1)
    c["bottles"] = int(app._clamp(c.get("bottles", 0), 0, 99999999, 0))
    c["revenue"] = round(app._clamp(c.get("revenue", 0.0), 0.0, 1e12, 0.0), 2)
    vols = c.get("volumes", [100, 250, 500, 750, 1000])
    prs = c.get("prices", [1, 2, 4, 6, 8])
    vcnt = c.get("vol_cnt", [0, 0, 0, 0, 0])
    if not isinstance(vols, list):
        vols = [100, 250, 500, 750, 1000]
    if not isinstance(prs, list):
        prs = [1, 2, 4, 6, 8]
    if not isinstance(vcnt, list):
        vcnt = [0, 0, 0, 0, 0]
    c["volumes"] = [int(app._clamp(vols[i] if i < len(vols) else 100, 50, 5000, 100)) for i in range(5)]
    c["prices"] = [round(app._clamp(prs[i] if i < len(prs) else 1, 0, 1000000, 1), 2) for i in range(5)]
    c["vol_cnt"] = [int(app._clamp(vcnt[i] if i < len(vcnt) else 0, 0, 99999999, 0)) for i in range(5)]
    c["cust_cnt"] = int(app._clamp(c.get("cust_cnt", 0), 0, 99999999, 0))
    c["cust_ml"] = int(app._clamp(c.get("cust_ml", 0), 0, 999999999, 0))
    if c.get("cur_key") not in CURRENCIES:
        c["cur_key"] = "cur_yer"
    c["meter"] = METER_TIME if PIN_FLOW < 0 else int(app._clamp(c.get("meter", METER_AUTO), 0, 2, METER_AUTO))
    c["t_ml_s"] = round(app._clamp(c.get("t_ml_s", 30.0), 0.5, 2000.0, 30.0), 3)
    c["t_dead"] = round(app._clamp(c.get("t_dead", 10.0), 0.0, 60.0, 10.0), 1)
    pt = c.get("cal_pt", [])
    try:
        pt = [float(pt[0]), float(pt[1]), float(pt[2])] if isinstance(pt, list) and len(pt) == 3 else []
    except Exception:
        pt = []
    c["cal_pt"] = pt
    tab = []
    for e in (c.get("spd_tab") or []):
        try:
            s_ = int(app._clamp(e[0], 1, 100, 0)); q_ = float(e[1]); r_ = float(e[2]) if len(e) > 2 else 0.0
            if s_ and q_ >= 0:
                tab.append([s_, round(q_, 3), round(max(0.0, r_), 1)])
        except Exception:
            pass
    tab.sort()
    c["spd_tab"] = tab[:21]
    c["spd_mode"] = int(app._clamp(c.get("spd_mode", 0), 0, 1, 0))
    c["spd_fixed"] = int(app._clamp(c.get("spd_fixed", 60), 20, 100, 60))
    c["slow_spd"] = int(app._clamp(c.get("slow_spd", 45), 10, 100, 45))
    c["slow_min"] = int(app._clamp(c.get("slow_min", 25), 10, 100, 25))
    c["soft_ms"] = int(app._clamp(c.get("soft_ms", 220), 0, 600, 220))
    c["brake_ms"] = int(app._clamp(c.get("brake_ms", 40), 0, 150, 40))
    c["head_k"] = round(app._clamp(c.get("head_k", 0.0), 0.0, 30.0, 0.0), 1)
    c["pot_lock"] = int(app._clamp(c.get("pot_lock", 0), 0, 1, 0))
    cols = c.get("colors")
    if not isinstance(cols, dict):
        cols = {}
    good = {}
    for k in cols:
        v = cols[k]
        try:
            good[str(k)[:16]] = [int(v[0]) & 255, int(v[1]) & 255, int(v[2]) & 255]
        except Exception:
            pass
    c["colors"] = good
    c["theme"] = int(app._clamp(c.get("theme", DEFAULT_THEME), 0, 3, DEFAULT_THEME))
    c["wifi_ssid"] = str(c.get("wifi_ssid", ""))[:64]
    c["wifi_pass"] = str(c.get("wifi_pass", ""))[:64]
    assid = str(c.get("ap_ssid", "ATRONIX-VF01")).strip()[:32]
    c["ap_ssid"] = assid if assid else "ATRONIX-VF01"
    apass = str(c.get("ap_pass", ""))[:32]
    c["ap_pass"] = apass if (not apass or len(apass) >= 8) else ""
    pin = str(c.get("admin_pin", "4826"))
    c["admin_pin"] = pin if pin.isdigit() and 4 <= len(pin) <= 8 else "4826"
    pw = str(c.get("pin_w", "1111"))
    c["pin_w"] = pw if pw.isdigit() and len(pw) == 4 else "1111"
    c["day_in"] = round(app._clamp(c.get("day_in", 0.0), 0.0, 1e6, 0.0), 1)
    cups = c.get("cups")
    if not isinstance(cups, list):
        cups = []
    good = []
    for i in range(5):
        e = cups[i] if i < len(cups) else []
        try:
            e = [int(app._clamp(e[0], 10, 100, 0)), int(app._clamp(e[1], 100, 300000, 0)),
                 int(app._clamp(e[2], 10, 100, 0)), int(app._clamp(e[3], 0, 300000, 0)),
                 int(app._clamp(e[4], 50, 100, 70)), int(app._clamp(e[5], 0, 5000, 0))]
            if not (e[0] and e[1] and e[2]):
                e = []
        except Exception:
            e = []
        good.append(e)
    c["cups"] = good
    lp = app._clamp(c.get("l_price", 0), 0, 1e7, 0)
    lp = int(lp) if lp == int(lp) else round(lp, 2)
    c["l_price"] = lp
    if lp > 0:
        prs = []
        for v in c["volumes"]:
            x = lp * v / 1000.0
            prs.append(int(x + 0.5) if lp == int(lp) and x >= 10 else round(x, 2))
        c["prices"] = prs
    c["gap_s"] = int(app._clamp(c.get("gap_s", 3), 0, 600, 3))
    c["cip_min"] = int(app._clamp(c.get("cip_min", 20), 1, 60, 20))
    c["portal"] = int(app._clamp(c.get("portal", 1), 0, 1, 1))
    c["cip_spd"] = int(app._clamp(c.get("cip_spd", 100), 20, 100, 100))
    c["cip_int_l"] = int(app._clamp(c.get("cip_int_l", 0), 0, 5000, 0))
    c["cip_l"] = round(app._clamp(c.get("cip_l", 0.0), 0.0, 100000.0, 0.0), 1)
    c["pump_s"] = int(app._clamp(c.get("pump_s", 0), 0, 2000000000, 0))
    c["wdt_on"] = int(app._clamp(c.get("wdt_on", 1), 0, 1, 1))
    c["buz_on"] = int(app._clamp(c.get("buz_on", 1), 0, 1, 1))
    c["pin_buz"] = _safe_gpio(c.get("pin_buz", -1), allow_in_only=False,
                              extra=(pins.BUZZER,))
    c["pin_float"] = _safe_gpio(c.get("pin_float", -1), allow_in_only=True)
    c["pin_cup"] = _safe_gpio(c.get("pin_cup", -1), allow_in_only=True)
    if c["pin_float"] >= 0 and c["pin_float"] == c["pin_buz"]:
        c["pin_float"] = -1
    if c["pin_cup"] >= 0 and c["pin_cup"] in (c["pin_buz"], c["pin_float"]):
        c["pin_cup"] = -1
    c["lang"] = int(app._clamp(c.get("lang", 0), 0, 1, 0))
    c["pot_curve"] = int(app._clamp(c.get("pot_curve", 0), 0, 1, 0))
    c["saver_s"] = int(app._clamp(c.get("saver_s", 120), 0, 1800, 120))
    cu = c.get("cust")
    try:
        cu = [int(app._clamp(cu[0], 10, 100, 0)), int(app._clamp(cu[1], -5000, 30000, 0)),
              int(app._clamp(cu[2], 100, 600000, 0)), int(app._clamp(cu[3], 10, 100, 0)),
              int(app._clamp(cu[4], 50, 100, 70)), int(app._clamp(cu[5], 100, 20000, 1000))]
        if not (cu[0] and cu[2] and cu[3]):
            cu = []
    except Exception:
        cu = []
    c["cust"] = cu
    c["schema"] = CFG_SCHEMA

def apply_wifi_file(app):
    try:
        with open(WIFI_FILE, "r") as f:
            lines = [l.strip("\r\n") for l in f.read().split("\n")]
    except Exception:
        return
    ssid = lines[0].strip() if lines else ""
    if ssid.lower() == "ap":
        app.cfg["wifi_ssid"] = ""; app.cfg["wifi_pass"] = ""
        print("wifi.txt: back to setup AP")
    elif ssid:
        app.cfg["wifi_ssid"] = ssid
        app.cfg["wifi_pass"] = lines[1] if len(lines) > 1 else ""
        print("wifi.txt: network set to", ssid)
    try:
        os.remove(WIFI_FILE)
    except Exception:
        pass

def cal_time(app, a, t, v):
    if t < 0.5:
        return {"error": "short", "msg": F.m("E-42")}
    d = app.cfg["t_dead"]; two = 0
    pt = app.cfg["cal_pt"]
    if pt and pt[1] > 0 and abs(pt[0] / pt[1] - a / t) >= 15:
        a1, t1, v1 = pt
        den = v * t1 - v1 * t
        if abs(den) > 1e-6:
            dn = (v * a1 - v1 * a) / den
            if 0 <= dn <= 60:
                d = dn; two = 1
    base = a - d * t
    if base <= 0:
        return {"error": "bad_model", "msg": F.m("E-43")}
    app.cfg["t_dead"] = round(d, 1)
    app.cfg["t_ml_s"] = (v / base) * (100.0 - d)
    app.cfg["cal_pt"] = [round(a, 3), round(t, 3), round(v, 1)]
    return {"ok": 1, "mode": "time", "two_point": two,
            "t_ml_s": round(app.cfg["t_ml_s"], 2), "t_dead": app.cfg["t_dead"]}
