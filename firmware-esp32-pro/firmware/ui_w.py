# شاشات الشبكة والواي فاي على الشاشة + لوحة المفاتيح بـ 6 أزرار (V_WIFI, V_OSK)
import gc, network
import ui_screens as U
import net_web
from ui_set import S, frame, foot, line, row_bi, hdr_bi, ar_txt, vscroll, go, V_MENU, V_WIFI, V_OSK

VIS = 5
PAGES = (
    ("1234567890", "qwertyuiop", "asdfghjkl_", "zxcvbnm.-@"),
    ("1234567890", "QWERTYUIOP", "ASDFGHJKL_", "ZXCVBNM.-@"),
    ("!#$%&*()+=", "~?/\\:;,'\"`", "[]{}<>|^~_", "zxcvbnm.-@"),
)
ACT_KEYS = ("a/A/#", "SPC", "DEL", "CLR", "OK")

def _ascii(s):
    out = []
    for ch in s:
        o = ord(ch)
        out.append(ch if 32 <= o <= 126 else "?")
    return "".join(out)

def draw(app, v):
    if v == V_WIFI:
        d_wifi(app)
    else:
        d_osk(app)

def buttons(app, now):
    if app.view == V_WIFI:
        b_wifi(app)
    else:
        b_osk(app)

def _rows(app):
    ap_s = "WPA2" if app.cfg.get("ap_pass") else "OPEN"
    base = [
        ("u_wpt", "PORTAL", "o_cap" if app.cfg.get("portal", 1) else "o_nrm",
         "CAPTIVE" if app.cfg.get("portal", 1) else "NORMAL"),
        ("u_wsc", "SCAN WIFI NETWORKS", None, "GO >"),
        ("u_wmn", "MANUAL SSID INPUT", None, "TYPE >"),
        ("", "AP SECURITY", None, ap_s),
        ("u_wfg", "FORGET & USE AP", None, "RESET"),
    ]
    ss = str(app.cfg.get("wifi_ssid", "")).strip()
    if ss:
        base.append(("u_wcn", "CONNECT: " + _ascii(ss)[:13], None, "GO >"))
    for n in S["nets"]:
        base.append(("", "NET: " + _ascii(n[0])[:15], None, "%ddB" % n[1]))
    return base

def d_wifi(app):
    frame(app)
    st = "STA" if net_web.wifi_connected() else ("AP" if net_web.net_mode == "ap" else "OFF")
    hdr_bi(app, "u_wifi", "WIFI: " + st, net_web.get_ip_str())
    _w_list(app, _rows(app))
    foot(app, "^v MOVE  OK=SELECT/TOGGLE  BACK=EXIT")

def _w_list(app, rows):
    n = len(rows)
    S["wsel"] = max(0, min(n - 1, S["wsel"]))
    if S["wsel"] < S["wtop"]:
        S["wtop"] = S["wsel"]
    elif S["wsel"] >= S["wtop"] + VIS:
        S["wtop"] = S["wsel"] - VIS + 1
    top = S["wtop"]
    for r in range(min(VIS, n - top)):
        _w_row(app, rows, top + r, r)
    vscroll(app, 90, 190, n, VIS, top)

def _w_row(app, rows, idx, r):
    t = app.ui.T(); y = 90 + r * 39
    ak, lbl, vk, val = rows[idx]
    bg, rtl = row_bi(app, y, 35, ak or None, lbl, idx == S["wsel"])
    col = U.COL_GREEN if (idx == 5 and app.cfg.get("wifi_ssid")) else t["accent"]
    if idx == 3 and not app.cfg.get("ap_pass"):
        col = U.COL_AMBER
    off = 6 if app.cfg.get("wifi_ssid") else 5
    if idx >= off:
        col = U.COL_GREEN if int(val[:-2]) > -70 else U.COL_AMBER
    ax = 34 if rtl else 438; al = "L" if rtl else "R"
    ar_txt(app, vk, val, ax, y + 10, col, bg, 2, al)

def _scan_wifi(app):
    line(app, "SCANNING WIFI...", 250, U.COL_AMBER, 2)
    gc.collect()
    nets = []; names = []
    was_on = False; s = None
    try:
        s = network.WLAN(network.STA_IF)
        was_on = s.active()
        if not was_on:
            s.active(True)
        app.feed()
        res = s.scan()
        app.feed()
        for n in sorted(res, key=lambda r: -r[3]):
            nm = n[0].decode("utf-8", "ignore")
            if nm and nm not in names:
                names.append(nm); nets.append([nm, n[3]])
            if len(nets) >= 10:
                break
    except Exception as e:
        print("wifi scan:", e)
    try:
        if s is not None and not was_on and not net_web.wifi_connected():
            s.active(False)
    except Exception:
        pass
    gc.collect()
    S["nets"] = nets
    d_wifi(app)

def b_wifi(app):
    if app.b_back.pressed:
        go(app, V_MENU); return
    rows = _rows(app); n = len(rows); o = S["wsel"]; otop = S["wtop"]
    if app.b_up.pressed:
        S["wsel"] = (o - 1) % n
    elif app.b_down.pressed:
        S["wsel"] = (o + 1) % n
    if S["wsel"] != o:
        m = S["wsel"]
        if m < otop:
            S["wtop"] = m
        elif m >= otop + VIS:
            S["wtop"] = m - VIS + 1
        if S["wtop"] != otop:
            _w_list(app, rows)
        else:
            _w_row(app, rows, o, o - S["wtop"])
            _w_row(app, rows, m, m - S["wtop"])
        return

    if o == 0 and (app.b_left.pressed or app.b_right.pressed or app.b_ok.pressed):
        app.cfg["portal"] = 0 if app.cfg.get("portal", 1) else 1
        app.save_cfg()
        _w_row(app, _rows(app), 0, 0 - S["wtop"])
        return
    if not app.b_ok.pressed:
        return
    if o == 1:
        _scan_wifi(app)
    elif o == 2:
        S["osk_m"] = 1; S["osk_t"] = str(app.cfg.get("wifi_ssid", "")); S["osk_ssid"] = ""
        S["osk_r"] = 0; S["osk_c"] = 0; S["osk_p"] = 0
        app.set_view(V_OSK)
    elif o == 3:
        S["osk_m"] = 2; S["osk_t"] = str(app.cfg.get("ap_pass", "")); S["osk_ssid"] = ""
        S["osk_r"] = 0; S["osk_c"] = 0; S["osk_p"] = 0
        app.set_view(V_OSK)
    elif o == 4:
        app.cfg["wifi_ssid"] = ""; app.cfg["wifi_pass"] = ""
        app.save_cfg()
        app.reconnect_with_ui(True)
    elif app.cfg.get("wifi_ssid") and o == 5:
        app.reconnect_with_ui(False)
    else:
        off = 6 if app.cfg.get("wifi_ssid") else 5
        idx = o - off
        if 0 <= idx < len(S["nets"]):
            S["osk_ssid"] = S["nets"][idx][0]
            S["osk_m"] = 0; S["osk_t"] = ""; S["osk_r"] = 0; S["osk_c"] = 0; S["osk_p"] = 0
            app.set_view(V_OSK)

# ============================================================================
# 2) لوحة المفاتيح على الشاشة بـ 6 أزرار (V_OSK)
# ============================================================================
def d_osk(app):
    frame(app)
    _osk_val(app)
    for r in range(5):
        for c in range(5 if r == 4 else 10):
            _osk_key(app, r, c)
    foot(app, "AP PASS: CLR+OK = OPEN (OR >=8 CHARS)" if S["osk_m"] == 2 else "^v < > MOVE  OK=PRESS  BACK=CANCEL")

def _osk_val(app):
    t = app.ui.T(); crd = t["card"]; tft = app.tft
    tft.fill_round_rect(22, 62, 436, 32, 8, t["pill"], crd)
    if S["osk_m"] == 1:
        pre = "SSID: "
    elif S["osk_m"] == 2:
        pre = "AP PASS: "
    else:
        pre = "PASS(" + _ascii(S["osk_ssid"])[:8] + "): "
    txt = pre + S["osk_t"]
    if len(txt) > 25:
        txt = pre + ".." + S["osk_t"][-(23 - len(pre)):]
    tft.txt(txt + "_", 30, 70, t["text"], t["pill"], 2, "L")

def _osk_key(app, r, c):
    t = app.ui.T(); crd = t["card"]; tft = app.tft
    sel = (r == S["osk_r"] and c == S["osk_c"])
    bg = t["sel_bg"] if sel else t["pill"]
    brd = t["sel_border"] if sel else t["border"]
    if r < 4:
        x = 22 + c * 44; y = 100 + r * 36
        tft.card(x, y, 40, 32, 6, bg, brd, None, 2 if sel else 1, crd)
        ch = PAGES[S["osk_p"]][r][c]
        tft.txt(ch, x + 20, y + 8, t["text"], bg, 2, "C")
    else:
        x = 22 + c * 88; y = 246
        lbl = ACT_KEYS[c]
        col = U.COL_GREEN if c == 4 else (U.COL_RED if c in (2, 3) else t["accent"])
        tft.card(x, y, 82, 34, 8, bg, brd, None, 2 if sel else 1, crd)
        tft.txt(lbl, x + 41, y + 9, col, bg, 2, "C")

def b_osk(app):
    if app.b_back.pressed:
        app.set_view(V_WIFI); return
    r = S["osk_r"]; c = S["osk_c"]
    nr, nc = r, c
    if app.b_up.pressed:
        nr = (r - 1) % 5
        nc = min(4 if nr == 4 else 9, c * 2 if r == 4 else (c // 2 if nr == 4 else c))
    elif app.b_down.pressed:
        nr = (r + 1) % 5
        nc = min(4 if nr == 4 else 9, c * 2 if r == 4 else (c // 2 if nr == 4 else c))
    elif app.b_left.pressed:
        nc = (c - 1) % (5 if r == 4 else 10)
    elif app.b_right.pressed:
        nc = (c + 1) % (5 if r == 4 else 10)
    if nr != r or nc != c:
        S["osk_r"] = nr; S["osk_c"] = nc
        _osk_key(app, r, c); _osk_key(app, nr, nc)
        return
    if not app.b_ok.pressed:
        return
    if r < 4:
        if len(S["osk_t"]) < 64:
            S["osk_t"] += PAGES[S["osk_p"]][r][c]
            _osk_val(app)
        return
    if c == 0:
        S["osk_p"] = (S["osk_p"] + 1) % len(PAGES)
        for rr in range(4):
            for cc in range(10):
                _osk_key(app, rr, cc)
    elif c == 1:
        if len(S["osk_t"]) < 64:
            S["osk_t"] += " "; _osk_val(app)
    elif c == 2:
        if S["osk_t"]:
            S["osk_t"] = S["osk_t"][:-1]; _osk_val(app)
    elif c == 3:
        S["osk_t"] = ""; _osk_val(app)
    else:
        if S["osk_m"] == 1:
            ss = S["osk_t"].strip()
            if not ss:
                return
            S["osk_ssid"] = ss; S["osk_m"] = 0; S["osk_t"] = ""
            S["osk_r"] = 0; S["osk_c"] = 0
            d_osk(app)
        elif S["osk_m"] == 2:
            pw = S["osk_t"]
            if pw and len(pw) < 8:
                foot(app, "NEED >= 8 CHARS OR EMPTY!"); return
            app.cfg["ap_pass"] = pw[:32]
            app.save_cfg(); app.reconnect_with_ui(True)
        else:
            app.cfg["wifi_ssid"] = S["osk_ssid"][:64]
            app.cfg["wifi_pass"] = S["osk_t"][:64]
            app.save_cfg()
            app.reconnect_with_ui(False)
