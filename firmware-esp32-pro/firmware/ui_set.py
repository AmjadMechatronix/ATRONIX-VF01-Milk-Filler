# قاعدة شاشات الإعدادات + محمل النصوص العربية المضغوط (ar_pack.bin) عند الحاجة فقط
import time, gc, sys, struct
import ui_screens as U

V_CHOOSE, V_INFO = 0, 7
V_PIN, V_MENU, V_CUPS, V_CUPCAL, V_MILK, V_QTY, V_LPRICE, V_WASH = range(10, 18)
V_LIST, V_VOLS, V_DIAG, V_WIFI, V_OSK, V_ADMPIN = range(18, 24)
V_SAVER, V_LOG, V_REPORT = 24, 25, 26

IDLE_OUT_MS = 180000
MSG_MS = 1500
GROUP = {
    V_MENU: "ui_menu",
    V_MILK: "ui_m", V_LPRICE: "ui_m", V_WASH: "ui_m",
    V_CUPS: "ui_b", V_CUPCAL: "ui_b",
    V_QTY: "ui_c",
    V_LIST: "ui_d",
    V_VOLS: "ui_e", V_DIAG: "ui_e",
    V_REPORT: "ui_f", V_LOG: "ui_f",
    V_WIFI: "ui_w", V_OSK: "ui_w",
}

S = {"dig": [0, 0, 0, 0, -1, -1, -1, -1], "pos": 0, "pmode": 0, "msg": 0, "back": 0, "pend": 0,
     "msel": 0, "mtop": 0, "csel": 0,
     "ph": 0, "spd": 0, "t0": 0, "T": 0, "p": 70, "ss": 30, "t1": 0, "t2": 0, "fld": 0,
     "ref": 500, "pts": [], "trim": 0,
     "add": 10, "last": 0, "upd": 0, "shown": -1,
     "qv": 500, "qn": 2, "qg": 3, "lp": 0.0, "wm": 20, "ws": 100,
     "cat": 0, "lsel": 0, "ltop": 0, "lstep": 0, "ckey": 0,
     "vcol": 0, "dmode": 0, "dsec": 5, "dspd": 50, "ddir": 1, "dml": 0.0,
     "nets": [], "wsel": 0, "wtop": 0,
     "osk_m": 0, "osk_t": "", "osk_r": 0, "osk_c": 0, "osk_p": 0, "osk_ssid": "",
     "apin": [4, 8, 2, 6, -1, -1, -1, -1], "lview_s": 0}
class _ARIdx:
    def __init__(self):
        self.buf = b""
        self.n = 0

    def _find(self, key):
        b = self.buf
        if not b or not key:
            return None
        kb = key.encode()
        kl0 = len(kb)
        p = 0
        lim = len(b)
        while p < lim:
            kl = b[p]
            p += 1
            if p + kl + 8 > lim:
                break
            if kl == kl0 and b[p:p + kl] == kb:
                return struct.unpack("<HHI", b[p + kl:p + kl + 8])
            p += kl + 8
        return None

    def __contains__(self, key):
        return self._find(key) is not None

    def __getitem__(self, key):
        r = self._find(key)
        if r is None:
            raise KeyError(key)
        return r

    def __len__(self):
        return self.n


_cur = [None, None]
_arf = None
AR = _ARIdx()


def _ar_open():
    global _arf
    if _arf is not None:
        return
    try:
        f = open("ar_pack.bin", "rb")
        hd = f.read(6)
        if hd[:4] != b"ARP1":
            f.close(); return
        n = struct.unpack("<H", hd[4:6])[0]
        kl = f.read(1)[0]
        f.read(kl + 4)
        d0 = struct.unpack("<I", f.read(4))[0]
        f.seek(6)
        AR.buf = f.read(d0 - 6)
        AR.n = n
        _arf = f
    except Exception as e:
        print("ar_pack:", e)


def cleanup():
    global _arf
    try:
        if _arf is not None:
            _arf.close()
    except Exception:
        pass
    _arf = None
    AR.buf = b""
    AR.n = 0
    S["cat_d"] = None
    gc.collect()

def is_ar(app):
    if app.cfg.get("lang", 0) != 0:
        return False
    _ar_open()
    return _arf is not None

def ar_txt(app, ar_key, en_txt, x, y, fg, bg, sc=2, align="L"):
    if ar_key and is_ar(app) and ar_key in AR:
        w, h, off = AR[ar_key]
        yy = y + max(0, (8 * sc - h) // 2)
        return app.tft.blit_file(_arf, off, w, h, x, yy, fg, bg, align)
    return app.tft.txt(en_txt, x, y, fg, bg, sc, align)

def grp(v):
    return GROUP.get(v, "ui_a")

def mod(v):
    name = grp(v)
    if _cur[0] != name:
        if _cur[0]:
            sys.modules.pop(_cur[0], None)
        _cur[0] = None; _cur[1] = None
        gc.collect()
        _cur[1] = __import__(name)
        _cur[0] = name
    return _cur[1]

def go(app, v):
    if v < V_PIN or v == V_INFO or v == V_SAVER or grp(v) == _cur[0]:
        app.set_view(v)
    else:
        S["pend"] = v

# ---------- أدوات رسم ----------
def frame(app, border=None):
    t = app.ui.T()
    app.ui.body()
    app.tft.card(12, 56, 456, 232, 18, t["card"], border or t["border"], t["shadow"], 2, t["bg"])
    return t, t["card"]

def foot(app, s):
    t = app.ui.T(); tft = app.tft
    tft.fill_rect(0, U.FOOT_Y, U.W, U.H - U.FOOT_Y, t["foot"])
    tft.hline(0, U.FOOT_Y, U.W, t["border"])
    tft.txt(s, 240, U.FOOT_Y + 6, t["muted"], t["foot"], 2, "C")

def line(app, s, y, col, sc=2):
    crd = app.ui.T()["card"]
    app.tft.fill_rect(24, y, 432, max(22, 8 * sc + 2), crd)
    if s:
        app.tft.txt(s, 240, y, col, crd, sc, "C")

def line_bi(app, ar_key, en_txt, y, col, sc=2):
    crd = app.ui.T()["card"]
    app.tft.fill_rect(24, y, 432, max(24, 8 * sc + 4), crd)
    ar_txt(app, ar_key, en_txt, 240, y, col, crd, sc, "C")

def row_bi(app, y, h, ar_key, en_txt, sel, w=428):
    t = app.ui.T(); crd = t["card"]
    bg = t["sel_bg"] if sel else crd
    app.tft.card(22, y, w, h, 10, bg, t["sel_border"] if sel else t["border"], None, 2, crd)
    rtl = bool(ar_key and is_ar(app) and ar_key in AR)
    if rtl:
        w0, h0, off = AR[ar_key]
        app.tft.blit_file(_arf, off, w0, h0, 22 + w - 12, y + (h - h0) // 2, t["text"], bg, "R")
    elif en_txt:
        app.tft.txt(en_txt, 34, y + (h - 16) // 2, t["text"], bg, 2, "L")
    return bg, rtl

def hdr(app, title, right=""):
    t = app.ui.T(); crd = t["card"]; tft = app.tft
    tft.fill_rect(22, 62, 436, 22, crd)
    tft.txt(title, 26, 65, t["accent"], crd, 2, "L")
    if right:
        tft.txt(right, 454, 65, t["muted"], crd, 2, "R")

def hdr_bi(app, ar_key, en_title, right=""):
    t = app.ui.T(); crd = t["card"]; tft = app.tft
    tft.fill_rect(22, 62, 436, 24, crd)
    if ar_key and is_ar(app) and ar_key in AR:
        w0, h0, off = AR[ar_key]
        tft.blit_file(_arf, off, w0, h0, 452, 63, t["accent"], crd, "R")
        if right:
            tft.txt(right, 26, 66, t["muted"], crd, 2, "L")
    else:
        tft.txt(en_title, 26, 65, t["accent"], crd, 2, "L")
        if right:
            tft.txt(right, 454, 65, t["muted"], crd, 2, "R")

def vscroll(app, y0, h, total, vis, top):
    t = app.ui.T(); crd = t["card"]; tft = app.tft
    x = 454
    tft.fill_rect(x, y0, 6, h, crd)
    if total <= vis:
        return
    tft.fill_round_rect(x, y0, 6, h, 3, t["pill"], crd)
    th = max(16, h * vis // total)
    ty = y0 + (h - th) * top // max(1, total - vis)
    tft.fill_round_rect(x, ty, 6, th, 3, t["accent"], t["pill"])

def step(app, small, big):
    if app.b_up.pressed:
        return small
    if app.b_down.pressed:
        return -small
    if app.b_right.pressed:
        return big
    if app.b_left.pressed:
        return -big
    return 0

def saved(app, ok, y, now):
    t = app.ui.T(); crd = t["card"]
    app.tft.fill_rect(24, y, 432, 26, crd)
    ar_txt(app, "saved" if ok else "save_no", "SAVED OK" if ok else "SAVE FAILED",
           240, y, U.COL_GREEN if ok else U.COL_RED, crd, 3, "C")
    S["back"] = time.ticks_add(now, MSG_MS)

# ---------- واجهة app_core ----------
def draw(app, v):
    S["last"] = time.ticks_ms(); S["upd"] = 0; S["shown"] = -1; S["pend"] = 0
    m = mod(v)
    try:
        import esp32
        print("ui view", v, "sys mem", sum([x[1] for x in esp32.idf_heap_info(esp32.HEAP_DATA)]), "py", gc.mem_free())
    except Exception:
        pass
    m.draw(app, v)

def buttons(app, now):
    if S["pend"]:
        return
    for b in app.btns:
        if b.pressed:
            S["last"] = now
            break
    mod(app.view).buttons(app, now)

def tick(app, now):
    v = app.view
    if S["pend"]:
        p = S["pend"]; S["pend"] = 0
        app.set_view(p)
        return
    if S["back"] and time.ticks_diff(now, S["back"]) >= 0:
        S["back"] = 0
        app.set_view(V_CUPS if v == V_CUPCAL else V_MENU)
        return
    if not (v == V_CUPCAL and S["ph"] == 1) and not (v == V_DIAG and S["ph"] == 1) and time.ticks_diff(now, S["last"]) >= IDLE_OUT_MS:
        app.set_view(V_CHOOSE)
        return
    m = mod(v)
    if hasattr(m, "tick"):
        m.tick(app, now)
