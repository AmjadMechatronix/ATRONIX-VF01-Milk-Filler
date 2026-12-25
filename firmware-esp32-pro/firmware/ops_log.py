# وحدة السجلات وتقارير الوردية (تُحمَّل عند الحاجة فقط ثم تُحذف لتوفير الذاكرة)
import os

LOG_FILE = "events.log"
LOG_OLD = "events.old"
LOG_MAX = 8192

def log_event(ts, etype, val=0.0, msg=""):
    try:
        try:
            if os.stat(LOG_FILE)[6] > LOG_MAX:
                try:
                    os.remove(LOG_OLD)
                except OSError:
                    pass
                os.rename(LOG_FILE, LOG_OLD)
        except OSError:
            pass
        clean = str(msg).replace("\n", " ").replace(",", ";")[:40]
        with open(LOG_FILE, "a") as f:
            f.write("%d,%s,%.2f,%s\n" % (int(ts), etype, float(val), clean))
    except Exception as e:
        print("log:", e)

def _read_lines(path, limit):
    out = []
    try:
        with open(path, "r") as f:
            for ln in f:
                ln = ln.strip()
                if ln:
                    out.append(ln)
                    if len(out) > limit:
                        out.pop(0)
    except OSError:
        pass
    return out

def read_events(limit=40):
    lines = _read_lines(LOG_FILE, limit)
    if len(lines) < limit:
        old = _read_lines(LOG_OLD, limit - len(lines))
        lines = old + lines
    res = []
    for ln in reversed(lines):
        p = ln.split(",", 3)
        if len(p) >= 3:
            res.append({
                "ts": int(p[0]) if p[0].lstrip("-").isdigit() else 0,
                "t": p[1],
                "v": p[2],
                "m": p[3] if len(p) > 3 else "",
            })
    return res

def shift_summary(app):
    c = app.cfg
    vc = c.get("vol_cnt") or [0, 0, 0, 0, 0]
    vols = c.get("volumes") or [100, 250, 500, 750, 1000]
    poured_ml = sum(int(vc[i]) * int(vols[i]) for i in range(5)) + int(c.get("cust_ml", 0))
    poured_l = round(poured_ml / 1000.0, 2)
    day_in = float(c.get("day_in", 0.0))
    return {
        "bottles": int(c.get("bottles", 0)),
        "revenue": round(float(c.get("revenue", 0.0)), 2),
        "day_in": round(day_in, 2),
        "poured_l": poured_l,
        "tank_l": round(float(c.get("tank_l", 0.0)), 2),
        "vol_cnt": vc,
        "volumes": vols,
        "cust_cnt": int(c.get("cust_cnt", 0)),
        "cust_ml": int(c.get("cust_ml", 0)),
        "pump_h": round(float(c.get("pump_s", 0)) / 3600.0, 2),
        "cip_l": round(float(c.get("cip_l", 0.0)), 1),
    }

def shift_csv(app):
    s = shift_summary(app)
    rows = [
        "ATRONIX VF-01 Pro - Shift Report",
        "Bottles,%d" % s["bottles"],
        "Revenue,%.2f" % s["revenue"],
        "Milk Added (L),%.2f" % s["day_in"],
        "Poured (L),%.2f" % s["poured_l"],
        "Tank Left (L),%.2f" % s["tank_l"],
        "Pump Runtime (h),%.2f" % s["pump_h"],
        "Since Last CIP (L),%.1f" % s["cip_l"],
        "",
        "Volume (ml),Count,Total (L)",
    ]
    for i in range(5):
        cnt = int(s["vol_cnt"][i]); v = int(s["volumes"][i])
        rows.append("%d,%d,%.2f" % (v, cnt, cnt * v / 1000.0))
    rows.append("CUSTOM,%d,%.2f" % (s["cust_cnt"], s["cust_ml"] / 1000.0))
    rows.append("")
    rows.append("Timestamp,Event,Value,Note")
    for ev in read_events(60):
        rows.append("%d,%s,%s,%s" % (ev["ts"], ev["t"], ev["v"], ev["m"]))
    return "\n".join(rows) + "\n"
