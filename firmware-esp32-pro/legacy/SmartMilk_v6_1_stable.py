# SmartMilk Pro v6.1 - Dark Pro Theme (Single-File Memory-Optimized)
import gc, os, time, json, math, socket, network
from machine import Pin, SPI, PWM, ADC
from micropython import const
try:
    import micropython
    micropython.alloc_emergency_exception_buf(128)
except Exception:
    pass

FW_VERSION = "6.1"
DEFAULT_THEME = const(3)

PIN_TFT_MISO = const(22)
PIN_TFT_MOSI = const(4)
PIN_TFT_SCK  = const(32)
PIN_TFT_CS   = const(26)
PIN_TFT_DC   = const(16)
PIN_TFT_RST  = const(15)
SCREEN_ROT   = const(1)
SPI_BAUD     = const(32000000)

PIN_BTN_BACK  = const(5)
PIN_BTN_UP    = const(21)
PIN_BTN_RIGHT = const(19)
PIN_BTN_DOWN  = const(18)
PIN_BTN_LEFT  = const(23)
PIN_BTN_OK    = const(17)

PIN_RPWM     = const(25)
PIN_LPWM     = const(14)
PIN_MOTOR_EN = const(27)
PIN_FLOW     = const(32)
PIN_POT      = const(34)
PIN_LAMP_RUN = const(33)
PIN_LAMP_ALM = const(13)

AP_SSID  = "SmartMilk_Setup"
AP_PASS  = "Smilk#8264"
HOSTNAME = "smartmilk"

DRY_RUN_START_MS = const(6000)
DRY_RUN_MS       = const(3500)
SETTLE_MS        = const(450)
DONE_SHOW_MS     = const(4000)
STOP_SHOW_MS     = const(4000)
MANUAL_MAX_MS    = const(60000)
CIP_MAX_MS       = const(1200000)
INFO_IDLE_MS     = const(30000)
SLOW_SPEED_PCT   = const(45)
SLOW_MIN_SPEED   = const(25)
HOLD_PUMP_MS     = const(350)
LOGIN_MAX_FAIL   = const(5)
LOGIN_LOCK_MS    = const(60000)
AUTH_TIMEOUT_MS  = const(43200000)
MAX_SESSIONS     = const(3)
USE_WDT          = False

CFG_FILE = "config.json"
CURRENCIES = ("cur_yer", "cur_sar", "cur_aed", "cur_usd")
cfg = {
    "tank_l": 40.0, "tank_cap": 50.0, "bottles": 0, "revenue": 0.0,
    "volumes": [100, 250, 500, 750, 1000], "prices": [1, 2, 4, 6, 8],
    "cur_key": "cur_yer", "cal_k": 450.0, "slow_pct": 90, "comp_ml": 0.0,
    "theme": DEFAULT_THEME, "wifi_ssid": "", "wifi_pass": "",
    "admin_pin": "4826", "schema": 3,
}

def _clamp(v, lo, hi, fb):
    try:
        v = float(v)
        return fb if v != v else max(lo, min(hi, v))
    except Exception:
        return fb

def normalize_cfg():
    cfg["tank_cap"] = _clamp(cfg.get("tank_cap", 50.0), 1.0, 5000.0, 50.0)
    cfg["tank_l"] = round(_clamp(cfg.get("tank_l", 40.0), 0.0, cfg["tank_cap"], 40.0), 3)
    cfg["cal_k"] = _clamp(cfg.get("cal_k", 450.0), 1.0, 100000.0, 450.0)
    cfg["slow_pct"] = int(_clamp(cfg.get("slow_pct", 90), 50, 98, 90))
    cfg["comp_ml"] = round(_clamp(cfg.get("comp_ml", 0.0), 0.0, 200.0, 0.0), 1)
    cfg["bottles"] = int(_clamp(cfg.get("bottles", 0), 0, 99999999, 0))
    cfg["revenue"] = round(_clamp(cfg.get("revenue", 0.0), 0.0, 1e12, 0.0), 2)
    vols = cfg.get("volumes")
    prs = cfg.get("prices")
    if not isinstance(vols, list): vols = [100, 250, 500, 750, 1000]
    if not isinstance(prs, list): prs = [1, 2, 4, 6, 8]
    cfg["volumes"] = [int(_clamp(vols[i] if i < len(vols) else 100, 50, 5000, 100)) for i in range(5)]
    cfg["prices"] = [round(_clamp(prs[i] if i < len(prs) else 1, 0, 1000000, 1), 2) for i in range(5)]
    if cfg.get("cur_key") not in CURRENCIES: cfg["cur_key"] = "cur_yer"
    cfg["theme"] = int(_clamp(cfg.get("theme", DEFAULT_THEME), 0, 3, DEFAULT_THEME))
    cfg["wifi_ssid"] = str(cfg.get("wifi_ssid", ""))[:64]
    cfg["wifi_pass"] = str(cfg.get("wifi_pass", ""))[:64]
    pin = str(cfg.get("admin_pin", "4826"))
    cfg["admin_pin"] = pin if pin.isdigit() and 4 <= len(pin) <= 8 else "4826"
    cfg["schema"] = 3

def save_cfg():
    try:
        tmp = CFG_FILE + ".tmp"
        with open(tmp, "w") as f: json.dump(cfg, f)
        try: os.remove(CFG_FILE)
        except Exception: pass
        os.rename(tmp, CFG_FILE)
    except Exception as e:
        print("save_cfg:", e)

def load_cfg():
    for name in (CFG_FILE, CFG_FILE + ".tmp"):
        try:
            with open(name, "r") as f: cfg.update(json.load(f))
            break
        except Exception: pass
    normalize_cfg()
    save_cfg()

load_cfg()
wdt = None
def feed():
    if wdt is not None:
        try: wdt.feed()
        except Exception: pass

ap = None; sta = None; net_mode = "offline"; scan_cache = []; ap_since_ms = 0

def _set_host():
    try: network.hostname(HOSTNAME)
    except Exception: pass

def _wifi_stop():
    global ap, sta, net_mode
    for i in (ap, sta):
        try:
            if i is not None: i.disconnect(); i.active(False)
        except Exception: pass
    ap = sta = None; net_mode = "offline"; gc.collect()

def _release_wifi():
    for idx in (network.STA_IF, network.AP_IF):
        try:
            o = network.WLAN(idx); o.disconnect(); o.active(False)
        except Exception: pass
        o = None; gc.collect()

def _scan_nets():
    global scan_cache
    # لا تفعل STA أثناء تشغيل AP؛ هذا هو سبب WiFi Out of Memory في الإقلاع.
    if ap is not None:
        try:
            if ap.active(): return
        except Exception:
            pass
    s = None
    try:
        s = network.WLAN(network.STA_IF); s.active(True); feed()
        res = sorted(s.scan(), key=lambda r: -r[3]); feed()
        nets = []; names = []
        for n in res:
            nm = n[0].decode("utf-8", "ignore")
            if nm and nm not in names:
                names.append(nm); nets.append([nm, n[3]])
            if len(nets) >= 15: break
        scan_cache = nets
    except Exception as e:
        print("scan:", e)
    try:
        if s is not None: s.active(False)
    except Exception: pass
    s = None; gc.collect()

def start_setup_ap(scan=False):
    global ap, net_mode, ap_since_ms
    _wifi_stop(); _release_wifi(); _set_host()
    if scan: _scan_nets()
    try:
        ap = network.WLAN(network.AP_IF); ap.active(True)
        try: ap.config(essid=AP_SSID, password=AP_PASS, authmode=network.AUTH_WPA_WPA2_PSK)
        except Exception: ap.config(essid=AP_SSID, password=AP_PASS)
        net_mode = "ap"; ap_since_ms = time.ticks_ms(); gc.collect()
        return True
    except Exception as e:
        print("AP:", e); _wifi_stop(); return False

def start_station(ssid, pw):
    global sta, net_mode
    _wifi_stop(); _set_host(); gc.collect()
    try:
        sta = network.WLAN(network.STA_IF); sta.active(True); sta.connect(ssid, pw)
        net_mode = "sta"
        for _ in range(48):
            if sta.isconnected(): gc.collect(); return True
            feed(); time.sleep_ms(250)
        raise OSError("timeout")
    except Exception as e:
        print("STA:", e); _wifi_stop(); start_setup_ap(False); return False

def connect_wifi():
    ssid = str(cfg.get("wifi_ssid", "")).strip()
    return start_station(ssid, str(cfg.get("wifi_pass", ""))) if ssid else start_setup_ap(False)

def wifi_ok():
    try: return sta is not None and sta.isconnected()
    except Exception: return False

def get_ip():
    try:
        if wifi_ok(): return sta.ifconfig()[0]
        if ap is not None and ap.active(): return ap.ifconfig()[0]
    except Exception: pass
    return "0.0.0.0"

def init_network_once():
    """حجز Wi‑Fi قبل الشاشة والأصول لتفادي فشل الذاكرة المتأخر."""
    gc.collect(); print("SM network start", gc.mem_free())
    try:
        if str(cfg.get("wifi_ssid", "")).strip():
            connect_wifi()
        else:
            start_setup_ap(False)
    except MemoryError:
        print("WiFi memory: fallback AP")
        _wifi_stop(); gc.collect()
        try: start_setup_ap(False)
        except Exception as e: print("WiFi disabled:", e)
    gc.collect(); print("SM network ready", gc.mem_free())

def ap_clients():
    try: return len(ap.status("stations")) if ap is not None else 0
    except Exception: return 1

init_network_once()

ASSET_FILE = "assets.bin"
BM = {}; DASH_OFF = 0; DASH_LEN = 0; DASH_ETAG = '"sm"'; _af = None
def _u16(b, i): return b[i] | (b[i + 1] << 8)
def _u32(b, i): return b[i] | (b[i + 1] << 8) | (b[i + 2] << 16) | (b[i + 3] << 24)

def load_assets():
    global _af, DASH_OFF, DASH_LEN, DASH_ETAG
    f = open(ASSET_FILE, "rb")
    hdr = f.read(6)
    if hdr[:4] != b"SMA1": raise ValueError("bad assets.bin")
    for _ in range(_u16(hdr, 4)):
        key = f.read(f.read(1)[0]).decode()
        m = f.read(12)
        w, h, off, ln = _u16(m, 0), _u16(m, 2), _u32(m, 4), _u32(m, 8)
        if key == "__dash__": DASH_OFF, DASH_LEN = off, ln
        elif key == "__etag__": BM[key] = (0, 0, off, ln)
        else: BM[key] = (w, h, off)
    e = BM.pop("__etag__", None)
    if e: f.seek(e[2]); DASH_ETAG = f.read(e[3]).decode()
    for k in list(BM.keys()):
        if len(k) == 2 and k[0] in "sml":
            w, h, off = BM[k]; f.seek(off)
            BM[k] = (w, h, f.read(((w + 7) // 8) * h))
    _af = f; gc.collect()

try: load_assets()
except Exception as e: print("assets.bin:", e)
print("SM assets ready", gc.mem_free())

def rgb(r, g, b): return bytes((r & 0xFC, g & 0xFC, b & 0xFC))
LINE_H = {"s": 14, "m": 22, "l": 29}
COLON_W = {"s": 7, "m": 10, "l": 13}

class ILI9488:
    def __init__(self, spi, cs, dc, rst, w=480, h=320, rot=1):
        gc.collect()
        self.spi = spi; self.cs = cs; self.dc = dc; self.rst = rst
        self.width = w; self.height = h
        cs.init(Pin.OUT, value=1); dc.init(Pin.OUT, value=0); rst.init(Pin.OUT, value=1)
        # مخازن صغيرة تكفي أكبر عنصر رسومي في assets.bin وتترك RAM للـ Wi‑Fi.
        self._buf = bytearray(3 * 192); self._mv = memoryview(self._buf); self._bc = None
        self._row = bytearray(3 * 8 * 32); self._rmv = memoryview(self._row)
        self._bm = bytearray(1024); self._bmv = memoryview(self._bm)
        self._win = bytearray(4); self._luts = {}; self._crn = {}
        rst.value(1); time.sleep_ms(20); rst.value(0); time.sleep_ms(50); rst.value(1); time.sleep_ms(120)
        self._cmd(0x01); time.sleep_ms(120); self._cmd(0x11); time.sleep_ms(120)
        self._cmd(0x3A, b'\x66')
        self._cmd(0x36, b'\x28' if rot == 1 else b'\xE8')
        self._cmd(0x29); time.sleep_ms(50)

    def _cmd(self, c, d=None):
        self.cs.value(0); self.dc.value(0); self.spi.write(bytes((c,)))
        if d is not None: self.dc.value(1); self.spi.write(d)
        self.cs.value(1)

    def _win_set(self, x0, y0, x1, y1):
        b = self._win; self.cs.value(0)
        self.dc.value(0); self.spi.write(b'\x2A')
        b[0] = x0 >> 8; b[1] = x0 & 255; b[2] = x1 >> 8; b[3] = x1 & 255
        self.dc.value(1); self.spi.write(b)
        self.dc.value(0); self.spi.write(b'\x2B')
        b[0] = y0 >> 8; b[1] = y0 & 255; b[2] = y1 >> 8; b[3] = y1 & 255
        self.dc.value(1); self.spi.write(b)
        self.dc.value(0); self.spi.write(b'\x2C'); self.dc.value(1)

    def _pat(self, col):
        if col == self._bc: return
        mv = self._mv; mv[0] = col[0]; mv[1] = col[1]; mv[2] = col[2]
        n = 3; tot = len(self._buf)
        while n < tot:
            m = min(n, tot - n); mv[n:n + m] = mv[0:m]; n += m
        self._bc = col

    def fill_rect(self, x, y, w, h, col):
        x = int(x); y = int(y); w = int(w); h = int(h)
        if x < 0: w += x; x = 0
        if y < 0: h += y; y = 0
        if x + w > self.width: w = self.width - x
        if y + h > self.height: h = self.height - y
        if w <= 0 or h <= 0: return
        self._pat(col); self._win_set(x, y, x + w - 1, y + h - 1)
        tot = w * h * 3; mv = self._mv; n = len(self._buf)
        while tot > n: self.spi.write(mv); tot -= n
        self.spi.write(mv[:tot]); self.cs.value(1)

    def fill(self, col): self.fill_rect(0, 0, self.width, self.height, col)
    def hline(self, x, y, w, col): self.fill_rect(x, y, w, 1, col)

    def _corner(self, r):
        c = self._crn.get(r)
        if c is None:
            c = [r - int(math.sqrt(max(0.0, r * r - (r - i - 0.5) ** 2)) + 0.5) for i in range(r)]
            self._crn[r] = c
        return c

    def rr_rows(self, x, y, w, h, r, r0, r1, col):
        r = min(r, w // 2, h // 2); r0 = max(0, r0); r1 = min(h, r1)
        if r1 <= r0: return
        ins = self._corner(r) if r > 1 else None; i = r0
        while i < r1:
            if ins is not None and i < r: d = ins[i]
            elif ins is not None and i >= h - r: d = ins[h - 1 - i]
            else:
                end = min(r1, h - r) if ins is not None else r1
                self.fill_rect(x, y + i, w, end - i, col); i = end; continue
            j = i + 1
            while j < r1 and ((j < r and ins[j] == d) or (j >= h - r and ins[h - 1 - j] == d)): j += 1
            self.fill_rect(x + d, y + i, w - 2 * d, j - i, col); i = j

    def fill_round_rect(self, x, y, w, h, r, col): self.rr_rows(x, y, w, h, r, 0, h, col)

    def card(self, x, y, w, h, r, bg, brd, shd=None, bw=2):
        if shd is not None: self.fill_round_rect(x + 2, y + 3, w, h, r, shd)
        self.fill_round_rect(x, y, w, h, r, brd)
        self.fill_round_rect(x + bw, y + bw, w - 2 * bw, h - 2 * bw, max(1, r - bw), bg)

    def fill_circle(self, cx, cy, r, col):
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(r * r - dy * dy) + 0.5)
            self.fill_rect(cx - dx, cy + dy, 2 * dx + 1, 1, col)

    def _lut(self, fg, bg):
        k = fg + bg; lut = self._luts.get(k)
        if lut is None:
            if len(self._luts) > 4: self._luts = {}
            lut = bytearray(192)
            for n in range(16):
                for b in range(4):
                    c = fg if n & (8 >> b) else bg; o = n * 12 + b * 3
                    lut[o] = c[0]; lut[o + 1] = c[1]; lut[o + 2] = c[2]
            lut = memoryview(lut); self._luts[k] = lut
        return lut

    def draw_bm(self, key, x, y, fg, bg, align="C"):
        bmp = BM.get(key)
        if bmp is None: return 0
        w, h, data = bmp
        if align == "C": x = int(x - w // 2)
        elif align == "R": x = int(x - w)
        x = max(0, min(self.width - w, int(x))); y = max(0, min(self.height - h, int(y)))
        rb = (w + 7) // 8
        if isinstance(data, int):
            _af.seek(data); _af.readinto(self._bmv[:rb * h]); data = self._bm
        lut = self._lut(fg, bg); mv = self._rmv; nb = w * 3
        self._win_set(x, y, x + w - 1, y + h - 1); i = 0
        for _ in range(h):
            p = 0
            for _ in range(rb):
                v = data[i]; i += 1; a = (v >> 4) * 12; b = (v & 15) * 12
                mv[p:p + 12] = lut[a:a + 12]; mv[p + 12:p + 24] = lut[b:b + 12]; p += 24
            self.spi.write(mv[:nb])
        self.cs.value(1); return w

    def bm_w(self, key): b = BM.get(key); return b[0] if b else 0

    def num_width(self, s, sz="m"):
        gap = 1 if sz == "s" else 2; tw = 0
        for ch in s:
            if ch == " ": tw += 6
            elif ch == ":": tw += COLON_W[sz] + gap
            elif (sz + ch) in BM: tw += BM[sz + ch][0] + gap
        return tw

    def draw_num(self, s, x, y, fg, bg, sz="m", align="C"):
        s = str(s); gap = 1 if sz == "s" else 2; lh = LINE_H[sz]; tw = self.num_width(s, sz)
        cx = int(x - tw // 2) if align == "C" else (int(x - tw) if align == "R" else int(x))
        for ch in s:
            if ch == " ": self.fill_rect(cx, y, 6, lh, bg); cx += 6
            elif ch == ":":
                cw = COLON_W[sz]; d = max(2, cw // 3 + 1)
                self.fill_rect(cx, y, cw + gap, lh, bg)
                self.fill_rect(cx + (cw - d) // 2, y + lh // 2 - d - 2, d, d, fg)
                self.fill_rect(cx + (cw - d) // 2, y + lh // 2 + 2, d, d, fg); cx += cw + gap
            else:
                k = sz + ch
                if k not in BM: continue
                gw, gh = BM[k][0], BM[k][1]
                oy = (lh - gh) if ch == "." else ((lh - gh) // 2 if ch in "-/" else 0)
                if oy > 0: self.fill_rect(cx, y, gw, oy, bg)
                if oy + gh < lh: self.fill_rect(cx, y + oy + gh, gw, lh - oy - gh, bg)
                self.draw_bm(k, cx, y + oy, fg, bg, "L")
                self.fill_rect(cx + gw, y, gap, lh, bg); cx += gw + gap
        return tw

    def num_box(self, s, bx, by, bw, fg, bg, sz="m", align="C"):
        s = str(s); lh = LINE_H[sz]; tw = self.num_width(s, sz)
        cx = bx + (bw - tw) // 2 if align == "C" else (bx + bw - tw if align == "R" else bx)
        if cx > bx: self.fill_rect(bx, by - 2, cx - bx, lh + 4, bg)
        e = cx + tw
        if e < bx + bw: self.fill_rect(e, by - 2, bx + bw - e, lh + 4, bg)
        self.fill_rect(cx, by - 2, tw, 2, bg); self.fill_rect(cx, by + lh, tw, 2, bg)
        self.draw_num(s, cx, by, fg, bg, sz, "L"); return tw

COL_GREEN = rgb(16, 185, 129); COL_RED = rgb(220, 38, 38); COL_RED_D = rgb(153, 27, 27)
COL_AMBER = rgb(245, 158, 11); COL_WHITE = rgb(255, 255, 255); COL_PINK = rgb(254, 202, 202)
COL_CIP = rgb(8, 47, 73); COL_CIP_2 = rgb(12, 74, 110); COL_CIP_T = rgb(186, 230, 253)

_th_idx = -1; _th = None
def T():
    global _th_idx, _th
    i = cfg["theme"] % 4
    if i == _th_idx and _th is not None: return _th
    _th_idx = i
    if i == 0:
        _th = {"bg": rgb(244, 247, 251), "hdr": rgb(15, 23, 42), "hdr_txt": COL_WHITE,
               "hdr_pill": rgb(30, 41, 59), "hdr_dim": rgb(71, 85, 105), "hdr_acc": rgb(14, 165, 233),
               "card": COL_WHITE, "border": rgb(203, 213, 225), "shadow": rgb(219, 228, 238),
               "sel_bg": rgb(224, 242, 254), "sel_border": rgb(2, 132, 199), "text": rgb(15, 23, 42),
               "accent": rgb(2, 132, 199), "muted": rgb(100, 116, 139), "pill": rgb(241, 245, 249),
               "foot": COL_WHITE, "milk": rgb(56, 189, 248), "milk_hi": rgb(186, 230, 253)}
    elif i == 1:
        _th = {"bg": rgb(236, 253, 245), "hdr": rgb(6, 78, 59), "hdr_txt": COL_WHITE,
               "hdr_pill": rgb(6, 95, 70), "hdr_dim": rgb(4, 120, 87), "hdr_acc": rgb(16, 185, 129),
               "card": COL_WHITE, "border": rgb(167, 243, 208), "shadow": rgb(198, 236, 218),
               "sel_bg": rgb(209, 250, 229), "sel_border": rgb(5, 150, 105), "text": rgb(6, 78, 59),
               "accent": rgb(5, 150, 105), "muted": rgb(71, 85, 105), "pill": rgb(236, 253, 245),
               "foot": COL_WHITE, "milk": rgb(52, 211, 153), "milk_hi": rgb(167, 243, 208)}
    elif i == 2:
        _th = {"bg": rgb(239, 246, 255), "hdr": rgb(30, 58, 138), "hdr_txt": COL_WHITE,
               "hdr_pill": rgb(29, 78, 216), "hdr_dim": rgb(37, 99, 235), "hdr_acc": rgb(96, 165, 250),
               "card": COL_WHITE, "border": rgb(191, 219, 254), "shadow": rgb(205, 222, 245),
               "sel_bg": rgb(219, 234, 254), "sel_border": rgb(37, 99, 235), "text": rgb(23, 37, 84),
               "accent": rgb(37, 99, 235), "muted": rgb(71, 85, 105), "pill": rgb(239, 246, 255),
               "foot": COL_WHITE, "milk": rgb(96, 165, 250), "milk_hi": rgb(191, 219, 254)}
    else:
        _th = {"bg": rgb(10, 16, 30), "hdr": rgb(17, 26, 46), "hdr_txt": COL_WHITE,
               "hdr_pill": rgb(30, 41, 64), "hdr_dim": rgb(51, 65, 85), "hdr_acc": rgb(14, 116, 144),
               "card": rgb(22, 32, 52), "border": rgb(44, 58, 84), "shadow": rgb(4, 8, 16),
               "sel_bg": rgb(12, 52, 78), "sel_border": rgb(56, 189, 248), "text": rgb(241, 245, 249),
               "accent": rgb(56, 189, 248), "muted": rgb(148, 163, 184), "pill": rgb(15, 23, 42),
               "foot": rgb(17, 26, 46), "milk": rgb(240, 249, 255), "milk_hi": COL_WHITE}
    return _th

gc.collect()
spi = SPI(2, baudrate=SPI_BAUD, polarity=0, phase=0,
          sck=Pin(PIN_TFT_SCK), mosi=Pin(PIN_TFT_MOSI), miso=Pin(PIN_TFT_MISO))
tft = ILI9488(spi, Pin(PIN_TFT_CS), Pin(PIN_TFT_DC), Pin(PIN_TFT_RST), rot=SCREEN_ROT)

rpwm = PWM(Pin(PIN_RPWM), freq=1000, duty=0)
lpwm = PWM(Pin(PIN_LPWM), freq=1000, duty=0)
motor_en = Pin(PIN_MOTOR_EN, Pin.OUT, value=0)
lamp_run = Pin(PIN_LAMP_RUN, Pin.OUT, value=0)
lamp_alm = Pin(PIN_LAMP_ALM, Pin.OUT, value=0)
pot = ADC(Pin(PIN_POT)); pot.atten(ADC.ATTN_11DB)

pulse_count = 0; last_flow_irq_ms = 0; pour_armed = False; stop_pulses = 1 << 29
def _flow_isr(p):
    global pulse_count, last_flow_irq_ms
    now = time.ticks_ms()
    if time.ticks_diff(now, last_flow_irq_ms) >= 2:
        pulse_count += 1; last_flow_irq_ms = now
        if pour_armed and pulse_count >= stop_pulses: motor_en.value(0)

flow_pin = Pin(PIN_FLOW, Pin.IN, Pin.PULL_UP)
try: flow_pin.irq(trigger=Pin.IRQ_RISING, handler=_flow_isr, hard=True)
except Exception: flow_pin.irq(trigger=Pin.IRQ_RISING, handler=_flow_isr)

def pulses_to_ml(p): return p * 1000.0 / cfg["cal_k"]
_dr = -1; _dl = -1
def _duty(r, l):
    global _dr, _dl
    if r != _dr: rpwm.duty(r); _dr = r
    if l != _dl: lpwm.duty(l); _dl = l
def pump_fwd(spd): _duty(int(max(0, min(100, spd)) * 10.23), 0); motor_en.value(1); lamp_run.value(1)
def pump_rev(spd): _duty(0, int(max(0, min(100, spd)) * 10.23)); motor_en.value(1); lamp_run.value(1)
def pump_stop():
    global pour_armed
    pour_armed = False; motor_en.value(0); _duty(0, 0); lamp_run.value(0)

class SmartBtn:
    def __init__(self, gpio, repeat=False):
        self.pin = Pin(gpio, Pin.IN, Pin.PULL_UP); time.sleep_ms(5)
        self.idle = self.pin.value(); self.last = self.idle; self.stable = self.idle
        self.t = time.ticks_ms(); self.pressed = False; self.released = False
        self.down_ms = 0; self.repeat = repeat; self.next_rep = 0

    @property
    def is_held(self): return self.stable != self.idle

    def update(self, now):
        self.pressed = False; self.released = False; r = self.pin.value()
        if r != self.last: self.t = now; self.last = r
        if time.ticks_diff(now, self.t) > 22 and r != self.stable:
            self.stable = r
            if r != self.idle:
                self.pressed = True; self.down_ms = now; self.next_rep = time.ticks_add(now, 420)
            else:
                self.released = True
        elif self.repeat and self.stable != self.idle and time.ticks_diff(now, self.next_rep) >= 0:
            self.pressed = True; self.next_rep = time.ticks_add(now, 120)

b_back = SmartBtn(PIN_BTN_BACK); b_up = SmartBtn(PIN_BTN_UP, True)
b_right = SmartBtn(PIN_BTN_RIGHT, True); b_down = SmartBtn(PIN_BTN_DOWN, True)
b_left = SmartBtn(PIN_BTN_LEFT, True); b_ok = SmartBtn(PIN_BTN_OK)
BTNS = (b_back, b_up, b_right, b_down, b_left, b_ok)

V_CHOOSE, V_KEYPAD, V_CONFIRM, V_POUR, V_DONE, V_CIP, V_ALARM, V_INFO, V_MANUAL, V_STOPPED = range(10)
ST_NAMES = ("جاهز", "إدخال كمية", "تأكيد", "جاري التعبئة", "اكتملت التعبئة",
            "غسيل CIP", "تنبيه", "معلومات", "تشغيل يدوي", "تم الإيقاف")
IDLE_VIEWS = (V_CHOOSE, V_INFO, V_KEYPAD, V_CONFIRM)

view = V_CHOOSE; sel_card = 1; kp_row = kp_col = 0; kp_str = "500"
target_ml = 250; filled_ml = 0.0; live_speed = 75; spd_f = 75.0
cip_active = False; cip_start = 0; alarm_key = "low_tank"; alarm_sub = "refill_hint"; alarm_blink = 0
pour_phase = 0; pour_start = 0; last_pulse_ms = 0; last_pulse_snap = 0; settle_ms = 0
pour_slow = False; cur_pour_spd = -1; pour_price = 0; view_ms = 0
manual_dir = 0; manual_start = 0; manual_hold = False; back_hold_armed = False
pending_wifi = False; pending_ap = False; hdr_dirty = True
last_spd = -1; last_tnk = -1.0; last_net = None
ui_last = 0; ui_sec = -1; bar_px = 0; bottle_px = 0; slow_shown = False; cd_w = -1; boot_ms = 0

def tank_pct(): return max(0, min(100, int(cfg["tank_l"] * 100 / max(0.1, cfg["tank_cap"]) + 0.5)))
def fmt_num(v):
    v = float(v)
    if abs(v - round(v)) < 0.005: return "%d" % int(round(v))
    s = "%.2f" % v
    return s[:-1] if s.endswith("0") else s
def fmt_vol(ml): return (fmt_num(ml / 1000.0), "liter") if (ml >= 1000 and ml % 100 == 0) else ("%d" % ml, "ml")
def fmt_mmss(ms): s = max(0, ms // 1000); return "%02d:%02d" % (s // 60, s % 60)
def price_for(ml):
    vols = cfg["volumes"]; prs = cfg["prices"]; best = 0; bd = 1 << 30
    for i in range(5):
        if vols[i] == ml: return prs[i]
        d = abs(vols[i] - ml)
        if d < bd: bd = d; best = i
    v = prs[best] * ml / max(1, vols[best])
    for p in prs:
        if p != int(p): return round(v, 2)
    return round(v)
def read_speed():
    s = (pot.read() + pot.read() + pot.read() + pot.read()) >> 2
    return max(20, min(100, 20 + int((s / 4095.0) * 80)))
def tank_col(pct): return COL_RED if pct < 10 else (COL_AMBER if pct < 25 else COL_GREEN)

W = const(480); H = const(320); HDR_H = const(48); FOOT_Y = const(294)
SPD_X = const(8); SPD_W = const(96); TNK_X = const(110); TNK_W = const(104); WIFI_X = const(222)
CARD_W = const(148); CARD_H = const(110); CARD_X = (322, 166, 10); CARD_Y = (58, 176)
KP_KEYS = (("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9"), ("DEL", "0", "OK"))
BOT_X = const(46); BOT_Y = const(108); BOT_W = const(92); BOT_H = const(166); BOT_R = const(18)
BI_X = const(50); BI_Y = const(112); BI_W = const(84); BI_H = const(158); BI_R = const(14)
PB_X = const(172); PB_Y = const(196); PB_W = const(280); PB_H = const(24)

def draw_header():
    global hdr_dirty, last_spd, last_tnk, last_net
    t = T(); tft.fill_rect(0, 0, W, HDR_H, t["hdr"]); tft.hline(0, HDR_H - 1, W, t["hdr_acc"])
    tft.fill_circle(454, 24, 15, t["hdr_acc"]); tft.draw_bm("i_drop", 454, 14, COL_WHITE, t["hdr_acc"])
    tft.draw_bm("title", 430, 14, t["hdr_txt"], t["hdr"], "R")
    tft.fill_round_rect(SPD_X, 9, SPD_W, 29, 10, t["hdr_pill"])
    tft.fill_round_rect(TNK_X, 9, TNK_W, 29, 10, t["hdr_pill"])
    last_spd = -1; last_tnk = -1.0; last_net = None
    draw_spd(); draw_tnk(); draw_wifi(); hdr_dirty = False

def draw_spd():
    global last_spd
    if live_speed == last_spd: return
    t = T(); p = t["hdr_pill"]
    if last_spd < 0: tft.draw_bm("i_bolt", SPD_X + 12, 14, COL_GREEN, p, "L")
    last_spd = live_speed; tft.num_box("%d%%" % live_speed, SPD_X + 28, 17, SPD_W - 34, COL_WHITE, p, "s")

def draw_tnk():
    global last_tnk
    v = round(cfg["tank_l"], 1)
    if v == last_tnk: return
    last_tnk = v; t = T(); p = t["hdr_pill"]; pct = tank_pct()
    fh = int(19 * pct / 100 + 0.5)
    tft.fill_rect(TNK_X + 10, 14, 9, 19 - fh, t["hdr_dim"])
    tft.fill_rect(TNK_X + 10, 33 - fh, 9, fh, tank_col(pct))
    tft.num_box((("%.1f" % v) if v < 100 else ("%d" % v)) + "L", TNK_X + 24, 17, TNK_W - 30, COL_WHITE, p, "s")

def draw_wifi(force=False):
    global last_net
    st = "sta" if wifi_ok() else net_mode
    if st == last_net and not force: return
    last_net = st; t = T()
    tft.draw_bm("i_wifi", WIFI_X, 16, COL_GREEN if st == "sta" else (COL_AMBER if st == "ap" else t["hdr_dim"]), t["hdr"], "L")

def draw_footer(h):
    t = T(); tft.fill_rect(0, FOOT_Y, W, H - FOOT_Y, t["foot"]); tft.hline(0, FOOT_Y, W, t["border"])
    tft.draw_bm(h, W // 2, FOOT_Y + 6, t["muted"], t["foot"])

def body(c=None): tft.fill_rect(0, HDR_H, W, H - HDR_H, c if c is not None else T()["bg"])
def pill_btn(x, y, w, h, bg, k, fg):
    tft.fill_round_rect(x, y, w, h, h // 2 - 2, bg)
    if k in BM: tft.draw_bm(k, x + w // 2, y + (h - BM[k][1]) // 2, fg, bg)

def draw_price(cx, y, pr, fg, bg, sz="s"):
    s = fmt_num(pr); cur = cfg["cur_key"]; nw = tft.num_width(s, sz); cw = tft.bm_w(cur)
    x0 = cx - (nw + 6 + cw) // 2
    if cur in BM: tft.draw_bm(cur, x0, y + (LINE_H[sz] - BM[cur][1]) // 2, fg, bg, "L")
    tft.draw_num(s, x0 + cw + 6, y, fg, bg, sz, "L")

def draw_vol(cx, y, ml, fg, ufg, bg, sz="m"):
    s, u = fmt_vol(ml); nw = tft.num_width(s, sz); uw = tft.bm_w(u)
    x0 = cx - (nw + 8 + uw) // 2
    if u in BM: tft.draw_bm(u, x0, y + LINE_H[sz] - BM[u][1], ufg, bg, "L")
    tft.draw_num(s, x0 + uw + 8, y, fg, bg, sz, "L")

def draw_card(idx, shd=False):
    t = T(); x = CARD_X[idx % 3]; y = CARD_Y[idx // 3]; sel = (idx == sel_card)
    bg = t["sel_bg"] if sel else t["card"]
    tft.card(x, y, CARD_W, CARD_H, 16, bg, t["sel_border"] if sel else t["border"], t["shadow"] if shd else None, 3 if sel else 1)
    if sel: tft.fill_round_rect(x + 28, y + 6, CARD_W - 56, 4, 2, t["accent"])
    cx = x + CARD_W // 2; bbg = t["sel_border"] if sel else t["pill"]; bfg = COL_WHITE if sel else t["muted"]
    if idx < 5:
        draw_vol(cx, y + 24, cfg["volumes"][idx], t["text"], t["accent"], bg)
        tft.fill_round_rect(x + 16, y + 68, CARD_W - 32, 30, 14, bbg)
        draw_price(cx, y + 76, cfg["prices"][idx], bfg, bbg)
    else:
        tft.draw_bm("custom", cx, y + 24, t["accent"] if sel else t["text"], bg)
        tft.fill_round_rect(x + 16, y + 68, CARD_W - 32, 30, 14, bbg)
        tft.draw_bm("custom_sub", cx, y + 74, bfg, bbg)

def draw_choose():
    body()
    for i in range(6): draw_card(i, True)
    draw_footer("h_nav")

def draw_kp_cell(r, c):
    t = T(); x = 14 + c * 80; y = 58 + r * 58; sel = (r == kp_row and c == kp_col)
    bg = t["sel_bg"] if sel else t["card"]
    tft.card(x, y, 72, 52, 12, bg, t["sel_border"] if sel else t["border"], None, 3 if sel else 1)
    v = KP_KEYS[r][c]
    if v == "DEL": tft.draw_bm("del", x + 36, y + 16, COL_RED, bg)
    elif v == "OK": tft.draw_bm("ok", x + 36, y + 16, COL_GREEN, bg)
    else: tft.draw_num(v, x + 36, y + 15, t["text"], bg, "m")

def kp_val():
    try: return int(kp_str) if kp_str else 0
    except Exception: return 0

def draw_kp_val():
    t = T(); v = kp_val(); ok = 50 <= v <= 5000
    tft.num_box(kp_str or "0", 278, 112, 170, t["accent"] if ok else COL_RED, t["pill"], "l")
    tft.fill_rect(264, 196, 198, 22, t["card"])
    if ok:
        tft.draw_bm("lbl_price", 452, 197, t["muted"], t["card"], "R")
        draw_price(332, 199, price_for(v), t["text"], t["card"])

def draw_keypad():
    t = T(); body()
    for r in range(4):
        for c in range(3): draw_kp_cell(r, c)
    tft.card(258, 58, 210, 226, 16, t["card"], t["accent"], None, 2)
    tft.draw_bm("enter_qty", 363, 70, t["text"], t["card"])
    tft.fill_round_rect(272, 102, 182, 50, 12, t["pill"])
    tft.draw_bm("ml", 363, 160, t["muted"], t["card"])
    tft.draw_bm("range", 363, 250, t["muted"], t["card"])
    draw_kp_val(); draw_footer("h_kp")

def draw_confirm():
    t = T(); crd = t["card"]; body()
    tft.card(36, 58, 408, 228, 18, crd, t["accent"], t["shadow"], 2)
    tft.draw_bm("confirm", 240, 72, t["text"], crd)
    draw_vol(240, 114, target_ml, t["accent"], t["muted"], crd, "l")
    tft.fill_round_rect(165, 158, 150, 32, 14, t["pill"])
    draw_price(240, 167, price_for(target_ml), t["text"], t["pill"])
    pill_btn(196, 214, 228, 50, COL_GREEN, "start_fill", COL_WHITE)
    pill_btn(56, 214, 126, 50, t["pill"], "btn_back", t["muted"])
    draw_footer("h_confirm")

def draw_pour():
    global bar_px, bottle_px, ui_sec, slow_shown
    t = T(); crd = t["card"]; body()
    tft.card(12, 56, 456, 232, 18, crd, COL_GREEN, t["shadow"], 2)
    cx = BOT_X + BOT_W // 2
    tft.fill_round_rect(cx - 19, 70, 38, 13, 4, t["accent"])
    tft.fill_rect(cx - 14, 83, 28, 28, t["border"])
    tft.fill_round_rect(BOT_X, BOT_Y, BOT_W, BOT_H, BOT_R, t["border"])
    tft.fill_rect(cx - 10, 83, 20, 30, t["pill"])
    tft.fill_round_rect(BI_X, BI_Y, BI_W, BI_H, BI_R, t["pill"])
    tft.draw_bm("pouring", 452, 66, COL_GREEN, crd, "R")
    tft.draw_bm("ml", PB_X + 2, 156, t["muted"], crd, "L")
    tft.fill_round_rect(PB_X, PB_Y, PB_W, PB_H, 12, t["pill"])
    tft.draw_bm("i_clock", 452, 236, t["muted"], crd, "R")
    tft.draw_bm("h_cancel", 452, 262, t["muted"], crd, "R")
    bar_px = bottle_px = 0; ui_sec = -1; slow_shown = False; pour_ui(time.ticks_ms())

def pour_ui(now):
    global ui_sec, slow_shown, bar_px, bottle_px
    t = T(); crd = t["card"]; pct = min(1.0, filled_ml / max(1, target_ml))
    tft.num_box("%d%%" % int(pct * 100), PB_X, 110, PB_W, t["text"], crd, "l")
    tft.num_box("%d / %d" % (int(filled_ml), target_ml), PB_X + 34, 154, PB_W - 34, t["accent"], crd, "m")
    px = int((PB_W - 8) * pct)
    if px > bar_px:
        tft.fill_rect(PB_X + 4 + PB_W - 8 - px, PB_Y + 4, px - bar_px, PB_H - 8, COL_AMBER if pour_slow else COL_GREEN)
        bar_px = px
    bpx = int(BI_H * pct)
    if bpx > bottle_px:
        r0 = BI_H - bpx; r1 = BI_H - bottle_px + (3 if bottle_px else 0)
        tft.rr_rows(BI_X, BI_Y, BI_W, BI_H, BI_R, r0, r1, t["milk"])
        tft.rr_rows(BI_X, BI_Y, BI_W, BI_H, BI_R, r0, r0 + 3, t["milk_hi"]); bottle_px = bpx
    sec = time.ticks_diff(now, pour_start) // 1000
    if sec != ui_sec: ui_sec = sec; tft.num_box(fmt_mmss(sec * 1000), 372, 237, 58, t["muted"], crd, "s", "R")
    if pour_slow and not slow_shown:
        slow_shown = True; tft.fill_round_rect(PB_X, 230, 118, 26, 12, COL_AMBER)
        tft.draw_bm("slow", PB_X + 59, 235, COL_WHITE, COL_AMBER)

def draw_res(ok):
    global cd_w
    t = T(); crd = t["card"]; body(); col = COL_GREEN if ok else COL_AMBER
    tft.card(12, 56, 456, 232, 18, crd, col, t["shadow"], 2)
    tft.fill_circle(104, 156, 50, col)
    tft.draw_bm("i_check" if ok else "i_pause", 104, 140 if ok else 139, COL_WHITE, col)
    tft.draw_bm("done" if ok else "stopped", 450, 72, col, crd, "R")
    sh = int(filled_ml + 0.5); draw_vol(318, 118, sh, t["text"], t["muted"], crd, "l")
    tft.fill_round_rect(208, 166, 220, 32, 14, t["pill"])
    if ok:
        tft.draw_bm("lbl_price", 414, 173, t["muted"], t["pill"], "R")
        draw_price(300, 175, pour_price, t["text"], t["pill"])
        tft.draw_bm("lbl_bottles", 428, 214, t["muted"], crd, "R")
        tft.num_box("%d" % cfg["bottles"], 214, 216, 112, t["accent"], crd, "s", "R")
    else:
        draw_price(318, 175, price_for(sh) if sh > 0 else 0, t["text"], t["pill"])
        tft.draw_bm("h_cont", 318, 212, t["muted"], crd)
    tft.fill_round_rect(32, 262, 416, 8, 4, t["pill"]); cd_w = -1

def res_cd(now, tot):
    global cd_w
    w = int(412 * (1 - min(tot, time.ticks_diff(now, view_ms)) / tot))
    if w == cd_w: return
    t = T()
    if cd_w < 0 or w > cd_w: tft.fill_rect(34, 264, w, 4, t["accent"])
    tft.fill_rect(34 + w, 264, (cd_w if cd_w >= 0 else 412) - w, 4, t["pill"]); cd_w = w

def draw_cip():
    body(COL_CIP); tft.fill_round_rect(30, 62, 420, 220, 20, COL_CIP_2)
    tft.draw_bm("i_cip", 240, 74, COL_WHITE, COL_CIP_2)
    tft.draw_bm("cip_title", 240, 142, COL_WHITE, COL_CIP_2)
    tft.draw_bm("cip_sub", 240, 178, COL_CIP_T, COL_CIP_2)
    tft.draw_bm("h_cip", 240, 250, COL_CIP_T, COL_CIP_2); cip_ui(time.ticks_ms(), True)

def cip_ui(now, force=False):
    global ui_sec
    sec = time.ticks_diff(now, cip_start) // 1000
    if sec == ui_sec and not force: return
    ui_sec = sec; tft.num_box(fmt_mmss(sec * 1000), 170, 210, 140, COL_WHITE, COL_CIP_2, "m")

def draw_alarm():
    body(COL_RED_D); tft.draw_bm("i_warn", 240, 64, COL_WHITE, COL_RED_D)
    tft.draw_bm(alarm_key, 240, 140, COL_WHITE, COL_RED_D)
    tft.draw_bm(alarm_sub, 240, 184, COL_PINK, COL_RED_D)
    tft.fill_round_rect(130, 230, 220, 44, 20, COL_RED)
    tft.draw_bm("h_cont", 240, 243, COL_WHITE, COL_RED)

def draw_manual():
    global ui_sec
    t = T(); crd = t["card"]; body(); col = COL_GREEN if manual_hold else COL_AMBER
    tft.card(12, 56, 456, 232, 18, crd, col, t["shadow"], 2)
    tft.draw_bm("manual_fwd" if manual_dir > 0 else "manual_rev", 240, 72, col, crd)
    tft.draw_bm("i_arrow_l" if manual_dir > 0 else "i_arrow_r", 240, 116, t["accent"], crd)
    tft.draw_bm("ml", 150, 166, t["muted"], crd, "L")
    tft.draw_bm("i_clock", 300, 212, t["muted"], crd, "L")
    tft.draw_bm("h_manual", 240, 252, t["muted"], crd)
    ui_sec = -1; manual_ui(time.ticks_ms())

def manual_ui(now):
    global ui_sec
    t = T(); crd = t["card"]
    tft.num_box("%d" % int(pulses_to_ml(pulse_count)), 184, 162, 150, t["text"], crd, "l")
    sec = time.ticks_diff(now, manual_start) // 1000
    if sec != ui_sec:
        ui_sec = sec; tft.num_box(fmt_mmss(max(0, MANUAL_MAX_MS - time.ticks_diff(now, manual_start))), 190, 212, 100, t["muted"], crd, "s", "R")

def draw_info():
    t = T(); crd = t["card"]; body()
    tft.card(12, 56, 456, 232, 18, crd, t["border"], t["shadow"], 1)
    tft.draw_bm("info_title", 448, 66, t["text"], crd, "R")
    rows = (98, 136, 174, 212, 250)
    for y in rows[1:]:
        for xx in range(32, 448, 8): tft.fill_rect(xx, y - 8, 4, 1, t["border"])
    tft.draw_bm("lbl_tank", 448, rows[0], t["muted"], crd, "R")
    pct = tank_pct(); tft.fill_round_rect(240, rows[0] + 2, 146, 14, 7, t["pill"])
    fw = int(142 * pct / 100)
    if fw > 4: tft.fill_round_rect(242 + 142 - fw, rows[0] + 4, fw, 10, 5, tank_col(pct))
    tft.draw_num("%d%%" % pct, 32, rows[0] + 2, t["text"], crd, "s", "L")
    tft.draw_num("%.1f/%dL" % (cfg["tank_l"], int(cfg["tank_cap"])), 92, rows[0] + 2, t["muted"], crd, "s", "L")
    tft.draw_bm("lbl_bottles", 448, rows[1], t["muted"], crd, "R")
    tft.draw_num("%d" % cfg["bottles"], 32, rows[1] + 2, t["text"], crd, "s", "L")
    tft.draw_bm("lbl_sales", 448, rows[2], t["muted"], crd, "R")
    cw = tft.bm_w(cfg["cur_key"]); tft.draw_bm(cfg["cur_key"], 32, rows[2], t["muted"], crd, "L")
    tft.draw_num(fmt_num(cfg["revenue"]), 32 + cw + 6, rows[2] + 2, t["text"], crd, "s", "L")
    tft.draw_bm("lbl_net", 448, rows[3], t["muted"], crd, "R")
    st = "sta" if wifi_ok() else net_mode
    tft.draw_bm("net_sta" if st == "sta" else ("net_ap" if st == "ap" else "net_off"), 32, rows[3],
                COL_GREEN if st == "sta" else (COL_AMBER if st == "ap" else COL_RED), crd, "L")
    tft.draw_bm("lbl_dash", 448, rows[4], t["muted"], crd, "R")
    tft.draw_num(get_ip(), 32, rows[4] + 2, t["accent"], crd, "s", "L")
    draw_footer("h_info")

def draw_conn():
    t = T(); tft.card(70, 112, 340, 104, 18, t["card"], t["accent"], t["shadow"], 2)
    tft.draw_bm("i_wifi", 240, 126, t["accent"], t["card"])
    tft.draw_bm("connecting", 240, 152, t["text"], t["card"])
    tft.draw_bm("net_wait", 240, 184, t["muted"], t["card"])

def draw_splash(p):
    t = T()
    if p <= 0:
        tft.fill(t["hdr"]); tft.fill_circle(240, 104, 50, t["hdr_acc"])
        tft.draw_bm("i_drop_big", 240, 74, COL_WHITE, t["hdr_acc"])
        tft.draw_bm("title", 240, 172, COL_WHITE, t["hdr"])
        tft.draw_bm("splash_sub", 240, 206, t["muted"], t["hdr"])
        tft.draw_num(FW_VERSION, 240, 290, t["hdr_dim"], t["hdr"], "s")
        tft.fill_round_rect(140, 250, 200, 8, 4, t["hdr_pill"])
    w = int(196 * min(1.0, p))
    if w > 0: tft.fill_rect(142, 252, w, 4, t["accent"])

def set_view(v):
    global view, view_ms
    view = v; view_ms = time.ticks_ms()
    if hdr_dirty: draw_header()
    else: draw_tnk(); draw_wifi()
    if v == V_CHOOSE: draw_choose()
    elif v == V_KEYPAD: draw_keypad()
    elif v == V_CONFIRM: draw_confirm()
    elif v == V_POUR: draw_pour()
    elif v == V_DONE: draw_res(True)
    elif v == V_STOPPED: draw_res(False)
    elif v == V_CIP: draw_cip()
    elif v == V_ALARM: draw_alarm()
    elif v == V_INFO: draw_info()
    elif v == V_MANUAL: draw_manual()
    gc.collect()

def raise_alarm(k, sub):
    global alarm_key, alarm_sub
    pump_stop(); alarm_key = k; alarm_sub = sub; lamp_alm.value(1); set_view(V_ALARM)

def deduct(ml):
    if ml > 0: cfg["tank_l"] = round(max(0.0, cfg["tank_l"] - ml / 1000.0), 3)

def start_pour():
    global pulse_count, filled_ml, pour_start, last_pulse_ms, last_pulse_snap, pour_phase
    global pour_armed, stop_pulses, pour_slow, cur_pour_spd, pour_price
    if cfg["tank_l"] < target_ml / 1000.0: raise_alarm("low_tank", "refill_hint"); return
    pour_price = price_for(target_ml)
    stop_ml = max(target_ml * 0.5, target_ml - cfg["comp_ml"])
    pour_armed = False; pulse_count = 0; filled_ml = 0.0
    stop_pulses = max(1, int(stop_ml * cfg["cal_k"] / 1000.0 + 0.5))
    now = time.ticks_ms(); pour_start = last_pulse_ms = now; last_pulse_snap = 0
    pour_phase = 1; pour_slow = False; cur_pour_spd = live_speed
    set_view(V_POUR); pour_armed = True; pump_fwd(live_speed)

def finish_pour(ok):
    global pour_phase, filled_ml
    pump_stop(); pour_phase = 0; filled_ml = pulses_to_ml(pulse_count); deduct(filled_ml)
    if ok:
        comp = cfg["comp_ml"] + 0.5 * (filled_ml - target_ml)
        cfg["comp_ml"] = round(max(0.0, min(200.0, target_ml * 0.25, comp)), 1)
        cfg["bottles"] += 1; cfg["revenue"] = round(cfg["revenue"] + pour_price, 2)
    save_cfg(); set_view(V_DONE if ok else V_STOPPED)

def abort_pour():
    if pour_phase: pump_stop(); time.sleep_ms(250); finish_pour(False)

def pour_tick(now):
    global filled_ml, last_pulse_snap, last_pulse_ms, pour_phase, settle_ms, pour_slow, cur_pour_spd, ui_last
    p = pulse_count; filled_ml = pulses_to_ml(p)
    if pour_phase == 1:
        if p >= stop_pulses or motor_en.value() == 0: pump_stop(); pour_phase = 2; settle_ms = now
        else:
            if p != last_pulse_snap: last_pulse_snap = p; last_pulse_ms = now
            if time.ticks_diff(now, last_pulse_ms) > (DRY_RUN_START_MS if p == 0 else DRY_RUN_MS):
                pump_stop(); pour_phase = 0; deduct(filled_ml); save_cfg(); raise_alarm("dry_run", "sensor_hint"); return
            if not pour_slow and filled_ml >= target_ml * (cfg["slow_pct"] / 100.0): pour_slow = True
            spd = max(SLOW_MIN_SPEED, int(live_speed * SLOW_SPEED_PCT / 100)) if pour_slow else live_speed
            if spd != cur_pour_spd: cur_pour_spd = spd; pump_fwd(spd)
    elif pour_phase == 2 and time.ticks_diff(now, settle_ms) >= SETTLE_MS:
        finish_pour(True); return
    if time.ticks_diff(now, ui_last) >= 100: ui_last = now; pour_ui(now)

def manual_begin(d, hold=False):
    global manual_dir, manual_hold, manual_start, pulse_count, last_pulse_ms, last_pulse_snap
    pump_stop(); pulse_count = 0; last_pulse_snap = 0; manual_dir = d; manual_hold = hold
    manual_start = last_pulse_ms = time.ticks_ms()
    pump_fwd(live_speed) if d > 0 else pump_rev(75)
    set_view(V_MANUAL)

def manual_end(alm=False):
    global manual_dir, manual_hold
    pump_stop()
    if manual_dir > 0: time.sleep_ms(180); deduct(pulses_to_ml(pulse_count)); save_cfg()
    manual_dir = 0; manual_hold = False
    raise_alarm("dry_run", "sensor_hint") if alm else set_view(V_CHOOSE)

def manual_tick(now):
    global last_pulse_snap, last_pulse_ms, ui_last
    if manual_hold and not b_back.is_held: manual_end(); return
    if time.ticks_diff(now, manual_start) >= MANUAL_MAX_MS: manual_end(); return
    p = pulse_count
    if p != last_pulse_snap: last_pulse_snap = p; last_pulse_ms = now
    if manual_dir > 0:
        if time.ticks_diff(now, last_pulse_ms) > (DRY_RUN_START_MS if p == 0 else DRY_RUN_MS): manual_end(True); return
        pump_fwd(live_speed)
    if time.ticks_diff(now, ui_last) >= 120: ui_last = now; manual_ui(now)

def cip_begin():
    global cip_active, cip_start, ui_sec
    cip_active = True; cip_start = time.ticks_ms(); ui_sec = -1; pump_fwd(100); set_view(V_CIP)

def cip_end():
    global cip_active
    cip_active = False; pump_stop(); set_view(V_CHOOSE)

def handle_buttons(now):
    global sel_card, kp_row, kp_col, kp_str, target_ml, pending_ap, back_hold_armed
    if view == V_ALARM:
        if b_back.pressed or b_ok.pressed: lamp_alm.value(0); set_view(V_CHOOSE)
        return
    if view == V_CIP:
        if b_back.pressed: cip_end()
        return
    if view == V_MANUAL:
        if not manual_hold and (b_back.pressed or b_ok.pressed): manual_end()
        return
    if view == V_CHOOSE:
        old = sel_card
        if b_up.pressed and sel_card >= 3: sel_card -= 3
        elif b_down.pressed and sel_card < 3: sel_card += 3
        elif b_left.pressed and sel_card % 3 < 2: sel_card += 1
        elif b_right.pressed and sel_card % 3 > 0: sel_card -= 1
        if old != sel_card: draw_card(old); draw_card(sel_card); return
        if b_ok.pressed:
            if sel_card == 5: kp_row = kp_col = 0; set_view(V_KEYPAD)
            else: target_ml = cfg["volumes"][sel_card]; set_view(V_CONFIRM)
            return
        if b_back.pressed: back_hold_armed = True
        if back_hold_armed:
            if b_back.is_held and time.ticks_diff(now, b_back.down_ms) >= HOLD_PUMP_MS:
                back_hold_armed = False
                raise_alarm("low_tank", "refill_hint") if cfg["tank_l"] <= 0 else manual_begin(1, True)
                return
            if b_back.released: back_hold_armed = False; set_view(V_INFO); return
        return
    if view == V_INFO:
        if b_back.pressed: set_view(V_CHOOSE)
        elif b_ok.pressed and net_mode != "ap": pending_ap = True
        return
    if view == V_KEYPAD:
        orw, ocl = kp_row, kp_col
        if b_up.pressed: kp_row = (kp_row - 1) % 4
        elif b_down.pressed: kp_row = (kp_row + 1) % 4
        elif b_left.pressed: kp_col = (kp_col - 1) % 3
        elif b_right.pressed: kp_col = (kp_col + 1) % 3
        if orw != kp_row or ocl != kp_col: draw_kp_cell(orw, ocl); draw_kp_cell(kp_row, kp_col); return
        if b_back.pressed: set_view(V_CHOOSE); return
        if b_ok.pressed:
            val = KP_KEYS[kp_row][kp_col]
            if val == "DEL": kp_str = kp_str[:-1] if len(kp_str) > 1 else "0"; draw_kp_val()
            elif val == "OK":
                v = kp_val()
                if 50 <= v <= 5000: target_ml = v; set_view(V_CONFIRM)
                else: kp_str = "0"; draw_kp_val()
            else:
                if kp_str == "0": kp_str = ""
                if len(kp_str) < 4: kp_str += val
                draw_kp_val()
        return
    if view == V_CONFIRM:
        if b_ok.pressed: start_pour()
        elif b_back.pressed: set_view(V_CHOOSE)
    elif view == V_POUR:
        if b_back.pressed and pour_phase == 1: abort_pour()
    elif view in (V_DONE, V_STOPPED):
        if b_ok.pressed or b_back.pressed: set_view(V_CHOOSE)

sessions = {}; login_fail = 0; login_lock_until = 0; srv = None; last_net_check = 0
REASONS = {200: "OK", 304: "Not Modified", 400: "Bad Request", 401: "Unauthorized", 404: "Not Found", 405: "Method Not Allowed", 409: "Conflict", 429: "Too Many Requests"}

def _sendall(cl, d):
    try: cl.sendall(d)
    except AttributeError: cl.write(d)

def send_json(cl, obj, st=200):
    b = json.dumps(obj).encode()
    h = ("HTTP/1.1 %d %s\r\nContent-Type: application/json\r\nContent-Length: %d\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n") % (st, REASONS.get(st, "OK"), len(b))
    _sendall(cl, h.encode() + b)

def serve_dash(cl, hdrs):
    if hdrs.get("if-none-match", "") == DASH_ETAG:
        _sendall(cl, ("HTTP/1.1 304 Not Modified\r\nETag: %s\r\nConnection: close\r\n\r\n" % DASH_ETAG).encode()); return
    h = ("HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Encoding: gzip\r\nContent-Length: %d\r\nCache-Control: no-cache\r\nETag: %s\r\nConnection: close\r\n\r\n") % (DASH_LEN, DASH_ETAG)
    _sendall(cl, h.encode()); mv = tft._bmv; left = DASH_LEN; pos = DASH_OFF
    while left > 0:
        n = min(left, len(tft._bm)); _af.seek(pos); _af.readinto(mv[:n]); _sendall(cl, mv[:n]); pos += n; left -= n

def _read_req(cl):
    cl.settimeout(0.8); buf = b""
    while True:
        i = buf.find(b"\r\n\r\n")
        if i >= 0: break
        if len(buf) > 4096: return None
        ch = cl.recv(768)
        if not ch: return None
        buf += ch
    lines = buf[:i].decode("utf-8", "ignore").split("\r\n"); body_b = buf[i + 4:]
    rl = lines[0].split(" "); method = rl[0]; path = rl[1] if len(rl) > 1 else "/"
    q = path.find("?")
    if q >= 0: path = path[:q]
    hdrs = {}
    for ln in lines[1:]:
        j = ln.find(":")
        if j > 0: hdrs[ln[:j].strip().lower()] = ln[j + 1:].strip()
    try: clen = min(2048, int(hdrs.get("content-length", "0")))
    except Exception: clen = 0
    while len(body_b) < clen:
        ch = cl.recv(clen - len(body_b))
        if not ch: break
        body_b += ch
    data = {}
    if body_b:
        try: data = json.loads(body_b.decode("utf-8", "ignore"))
        except Exception: data = {}
    return method, path, hdrs, (data if isinstance(data, dict) else {})

def handle_api(cl, method, path, data):
    global pending_wifi, pending_ap, hdr_dirty
    if path == "/api/status":
        now = time.ticks_ms()
        send_json(cl, {
            "v": FW_VERSION, "view": view, "state_txt": ST_NAMES[view],
            "tank_l": round(cfg["tank_l"], 2), "tank_cap": cfg["tank_cap"], "bottles": cfg["bottles"],
            "revenue": cfg["revenue"], "speed": live_speed, "pulses": pulse_count,
            "filled_ml": round(filled_ml if view in (V_POUR, V_DONE, V_STOPPED) else (pulses_to_ml(pulse_count) if view == V_MANUAL else 0), 1),
            "target_ml": target_ml, "cip": cip_active, "cip_s": time.ticks_diff(now, cip_start) // 1000 if cip_active else 0,
            "manual": manual_dir, "alarm": alarm_key if view == V_ALARM else "",
            "volumes": cfg["volumes"], "prices": cfg["prices"], "cur_key": cfg["cur_key"],
            "cal_k": cfg["cal_k"], "slow_pct": cfg["slow_pct"], "comp_ml": cfg["comp_ml"], "theme": cfg["theme"],
            "net_mode": "sta" if wifi_ok() else net_mode, "wifi_ssid": cfg["wifi_ssid"],
            "ip": get_ip(), "host": HOSTNAME + ".local", "ap_ssid": AP_SSID,
            "uptime_s": time.ticks_diff(now, boot_ms) // 1000, "mem": gc.mem_free(),
        }); return
    if path == "/api/wifi_scan":
        if wifi_ok():
            nets = []; names = []
            try:
                for n in sorted(sta.scan(), key=lambda r: -r[3]):
                    s = n[0].decode("utf-8", "ignore")
                    if s and s not in names: names.append(s); nets.append([s, n[3]])
                    if len(nets) >= 15: break
            except Exception: pass
            send_json(cl, {"nets": nets, "cached": 0}); return
        send_json(cl, {"nets": scan_cache, "cached": 1}); return
    if method != "POST": send_json(cl, {"error": "method"}, 405); return
    if path == "/api/tank":
        a = data.get("action")
        if a == "full": cfg["tank_l"] = cfg["tank_cap"]
        elif a == "add": cfg["tank_l"] = min(cfg["tank_cap"], cfg["tank_l"] + _clamp(data.get("liters", 10), 0.1, cfg["tank_cap"], 10.0))
        elif a == "set": cfg["tank_l"] = _clamp(data.get("liters", cfg["tank_l"]), 0.0, cfg["tank_cap"], cfg["tank_l"])
        elif a == "cap": cfg["tank_cap"] = _clamp(data.get("cap", cfg["tank_cap"]), 1.0, 5000.0, cfg["tank_cap"]); normalize_cfg()
        else: send_json(cl, {"error": "bad_tank"}, 400); return
        save_cfg(); send_json(cl, {"ok": 1}); return
    if path == "/api/motor":
        a = data.get("action")
        if a == "stop":
            if view == V_POUR: abort_pour()
            elif view == V_MANUAL: manual_end()
            elif view == V_CIP: cip_end()
            else: pump_stop()
            send_json(cl, {"ok": 1}); return
        if view not in IDLE_VIEWS and view != V_MANUAL: send_json(cl, {"error": "busy"}, 409); return
        if a == "forward":
            if cfg["tank_l"] <= 0: send_json(cl, {"error": "tank_empty"}, 409); return
            manual_begin(1, False)
        elif a == "reverse": manual_begin(-1, False)
        else: send_json(cl, {"error": "bad_motor"}, 400); return
        send_json(cl, {"ok": 1}); return
    if path == "/api/cip":
        if bool(data.get("active")):
            if view not in IDLE_VIEWS: send_json(cl, {"error": "busy"}, 409); return
            cip_begin()
        elif cip_active: cip_end()
        send_json(cl, {"ok": 1}); return
    if path == "/api/alarm_ack":
        if view == V_ALARM: lamp_alm.value(0); set_view(V_CHOOSE)
        send_json(cl, {"ok": 1}); return
    if path == "/api/settings":
        if isinstance(data.get("volumes"), list): cfg["volumes"] = data["volumes"]
        if isinstance(data.get("prices"), list): cfg["prices"] = data["prices"]
        if data.get("cur_key") in CURRENCIES: cfg["cur_key"] = data["cur_key"]
        if "cal_k" in data: cfg["cal_k"] = _clamp(data["cal_k"], 1.0, 100000.0, cfg["cal_k"])
        if "slow_pct" in data: cfg["slow_pct"] = data["slow_pct"]
        if data.get("reset_comp"): cfg["comp_ml"] = 0.0
        normalize_cfg(); save_cfg()
        if view in (V_CHOOSE, V_INFO, V_CONFIRM): set_view(view)
        send_json(cl, {"ok": 1}); return
    if path == "/api/theme":
        cfg["theme"] = int(_clamp(data.get("theme", 0), 0, 3, 0)); save_cfg(); hdr_dirty = True; set_view(view)
        send_json(cl, {"ok": 1}); return
    if path == "/api/reset_counters":
        cfg["bottles"] = 0; cfg["revenue"] = 0.0; save_cfg()
        if view == V_INFO: set_view(V_INFO)
        send_json(cl, {"ok": 1}); return
    if path == "/api/pin":
        nw = str(data.get("new", ""))
        if str(data.get("old", "")) != cfg["admin_pin"]: send_json(cl, {"error": "bad_old"}, 400); return
        if not (nw.isdigit() and 4 <= len(nw) <= 8): send_json(cl, {"error": "bad_new"}, 400); return
        cfg["admin_pin"] = nw; save_cfg(); send_json(cl, {"ok": 1}); return
    if path == "/api/wifi_save":
        ssid = str(data.get("ssid", "")).strip()[:64]
        if not ssid: send_json(cl, {"error": "empty_ssid"}, 400); return
        cfg["wifi_ssid"] = ssid; cfg["wifi_pass"] = str(data.get("password", ""))[:64]; save_cfg(); pending_wifi = True
        send_json(cl, {"ok": 1, "reconnecting": 1, "host": HOSTNAME + ".local"}); return
    if path == "/api/wifi_forget":
        cfg["wifi_ssid"] = ""; cfg["wifi_pass"] = ""; save_cfg(); pending_ap = True
        send_json(cl, {"ok": 1}); return
    send_json(cl, {"error": "not_found"}, 404)

def handle_http():
    global login_fail, login_lock_until
    if srv is None: return
    try: cl, _ = srv.accept()
    except OSError: return
    try:
        req = _read_req(cl)
        if req is None: return
        method, path, hdrs, data = req
        if not path.startswith("/api/"):
            if path == "/favicon.ico": _sendall(cl, b"HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n")
            else: serve_dash(cl, hdrs)
            return
        if path == "/api/login":
            now = time.ticks_ms()
            if login_lock_until and time.ticks_diff(login_lock_until, now) > 0:
                send_json(cl, {"error": "locked", "wait": time.ticks_diff(login_lock_until, now) // 1000 + 1}, 429); return
            if method == "POST" and str(data.get("pin", "")) == cfg["admin_pin"]:
                login_fail = 0; login_lock_until = 0
                if len(sessions) >= MAX_SESSIONS:
                    oldest = min(sessions, key=lambda k: sessions[k]); del sessions[oldest]
                try: rnd = os.urandom(12)
                except Exception: rnd = bytes([time.ticks_us() & 255 for _ in range(12)])
                tok = "".join("%02x" % b for b in rnd); sessions[tok] = now
                send_json(cl, {"ok": 1, "token": tok}); return
            login_fail += 1; left = LOGIN_MAX_FAIL - login_fail
            if left <= 0:
                login_fail = 0; login_lock_until = time.ticks_add(now, LOGIN_LOCK_MS)
                send_json(cl, {"error": "locked", "wait": LOGIN_LOCK_MS // 1000}, 429); return
            send_json(cl, {"error": "invalid_pin", "left": left}, 401); return
        tok = hdrs.get("x-auth", "")
        last = sessions.get(tok)
        if last is None or time.ticks_diff(time.ticks_ms(), last) > AUTH_TIMEOUT_MS:
            if tok in sessions: del sessions[tok]
            send_json(cl, {"auth_required": 1}, 401); return
        sessions[tok] = time.ticks_ms()
        if path == "/api/logout": del sessions[tok]; send_json(cl, {"ok": 1}); return
        handle_api(cl, method, path, data)
    except Exception as e:
        print("HTTP:", e)
    finally:
        try: cl.close()
        except Exception: pass

def reconnect_ui(to_ap=False):
    pump_stop(); draw_conn()
    start_setup_ap(False) if to_ap else connect_wifi()
    set_view(V_INFO)

def boot():
    global live_speed, spd_f, boot_ms, wdt, srv
    boot_ms = time.ticks_ms(); print("SM boot", gc.mem_free()); pump_stop(); draw_splash(0)
    live_speed = read_speed(); spd_f = float(live_speed); draw_splash(0.25); print("SM display ready", gc.mem_free())
    # الشبكة حُجزت مرة واحدة قبل تحميل الشاشة؛ لا نعيد تهيئتها هنا.
    gc.collect(); draw_splash(0.8); print("SM network/display", gc.mem_free())
    try:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("", 80)); srv.listen(3); srv.setblocking(False)
    except Exception as e:
        print("HTTP:", e); srv = None
    draw_splash(1.0); print("SM socket ready", gc.mem_free())
    if USE_WDT:
        try:
            from machine import WDT
            wdt = WDT(timeout=20000)
        except Exception: wdt = None
    time.sleep_ms(120); set_view(V_CHOOSE)

def run():
    global live_speed, spd_f, pending_wifi, pending_ap, alarm_blink, last_net_check
    last_adc = 0; last_hdr = 0
    while True:
        try:
            now = time.ticks_ms(); feed()
            if time.ticks_diff(now, last_adc) >= 40:
                last_adc = now; spd_f = spd_f * 0.75 + read_speed() * 0.25; sp = int(spd_f + 0.5)
                if abs(sp - live_speed) >= 2 or (sp != live_speed and sp in (20, 100)): live_speed = sp
                draw_spd()
            for b in BTNS: b.update(now)
            handle_buttons(now); handle_http()
            if view == V_POUR: pour_tick(now)
            elif view == V_MANUAL: manual_tick(now)
            elif view == V_CIP: cip_end() if time.ticks_diff(now, cip_start) >= CIP_MAX_MS else cip_ui(now)
            elif view == V_ALARM:
                if time.ticks_diff(now, alarm_blink) >= 500: alarm_blink = now; lamp_alm.value(0 if lamp_alm.value() else 1)
            elif view == V_DONE:
                res_cd(now, DONE_SHOW_MS)
                if time.ticks_diff(now, view_ms) >= DONE_SHOW_MS: set_view(V_CHOOSE)
            elif view == V_STOPPED:
                res_cd(now, STOP_SHOW_MS)
                if time.ticks_diff(now, view_ms) >= STOP_SHOW_MS: set_view(V_CHOOSE)
            elif view == V_INFO and time.ticks_diff(now, view_ms) >= INFO_IDLE_MS: set_view(V_CHOOSE)
            if view in IDLE_VIEWS:
                if pending_wifi: pending_wifi = False; reconnect_ui(False)
                elif pending_ap: pending_ap = False; reconnect_ui(True)
                elif time.ticks_diff(now, last_net_check) >= 20000:
                    last_net_check = now; ssid = cfg["wifi_ssid"]
                    if net_mode == "sta" and sta is not None and ssid:
                        try:
                            if not sta.isconnected() and sta.status() != network.STAT_CONNECTING: sta.connect(ssid, cfg["wifi_pass"])
                        except Exception: pass
                    elif net_mode == "ap" and ssid and view == V_CHOOSE and time.ticks_diff(now, ap_since_ms) > 180000 and ap_clients() == 0:
                        reconnect_ui(False)
            if time.ticks_diff(now, last_hdr) >= 1000: last_hdr = now; draw_tnk(); draw_wifi()
            time.sleep_ms(3)
        except KeyboardInterrupt:
            pump_stop(); raise
        except Exception as e:
            print("Loop:", e); pump_stop()
            try: set_view(V_CHOOSE)
            except Exception: pass
            time.sleep_ms(200)

if __name__ == "__main__":
    try:
        boot()
        run()
    except MemoryError as e:
        pump_stop()
        print("SM FATAL MEMORY", e, "free", gc.mem_free())
