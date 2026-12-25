import gc
import sys
import time
from tft_drv import rgb, BM, LINE_H
import net_web
import fault_codes as F

W, H = 480, 320
HDR_H = 48
FOOT_Y = 294
SPD_X, SPD_W = 8, 96
TNK_X, TNK_W = 110, 104
WIFI_X = 220

COL_GREEN   = rgb(16, 185, 129)
COL_GREEN_D = rgb(5, 150, 105)
COL_RED     = rgb(220, 38, 38)
COL_RED_D   = rgb(153, 27, 27)
COL_AMBER   = rgb(245, 158, 11)
COL_WHITE   = rgb(255, 255, 255)
COL_PINK    = rgb(254, 202, 202)
COL_CIP     = rgb(8, 47, 73)
COL_CIP_2   = rgb(12, 74, 110)
COL_CIP_T   = rgb(186, 230, 253)
COL_NAVY    = rgb(10, 16, 30)
COL_NAVY_C  = rgb(22, 32, 52)
COL_CYAN    = rgb(56, 189, 248)

_TKEYS = ("bg", "hdr", "hdr_txt", "hdr_pill", "hdr_dim", "hdr_acc", "card", "border", "shadow",
          "sel_bg", "sel_border", "text", "accent", "muted", "pill", "foot", "milk", "milk_hi")
_TPAL = (
    b'\xf4\xf7\xfb\x0f\x17*\xff\xff\xff\x1e);GUi\x0e\xa5\xe9\xff\xff\xff\xcb\xd5\xe1\xdb\xe4\xee\xe0\xf2\xfe\x02\x84\xc7\x0f\x17*\x02\x84\xc7dt\x8b\xf1\xf5\xf9\xff\xff\xff8\xbd\xf8\xba\xe6\xfd'
    b'\xec\xfd\xf5\x06N;\xff\xff\xff\x06_F\x04xW\x10\xb9\x81\xff\xff\xff\xa7\xf3\xd0\xc6\xec\xda\xd1\xfa\xe5\x05\x96i\x06N;\x05\x96iGUi\xec\xfd\xf5\xff\xff\xff4\xd3\x99\xa7\xf3\xd0'
    b'\xef\xf6\xff\x1e:\x8a\xff\xff\xff\x1dN\xd8%c\xeb`\xa5\xfa\xff\xff\xff\xbf\xdb\xfe\xcd\xde\xf5\xdb\xea\xfe%c\xeb\x17%T%c\xebGUi\xef\xf6\xff\xff\xff\xff`\xa5\xfa\xbf\xdb\xfe'
    b'\n\x10\x1e\x11\x1a.\xff\xff\xff\x1e)@3AU\x0et\x90\x16 4,:T\x04\x08\x10\x0c4N8\xbd\xf8\xf1\xf5\xf98\xbd\xf8\x94\xa3\xb8\x0f\x17*\x11\x1a.\xf0\xf9\xff\xff\xff\xff'
)


def _idle(fn, *a):
    gc.collect()
    import ui_idle
    try:
        return getattr(ui_idle, fn)(*a)
    finally:
        sys.modules.pop("ui_idle", None)
        gc.collect()


def get_theme(idx):
    o = (idx % 4) * 54
    th = {}
    for i, k in enumerate(_TKEYS):
        p = o + i * 3
        th[k] = rgb(_TPAL[p], _TPAL[p + 1], _TPAL[p + 2])
    return th


CARD_W, CARD_H = 148, 110
CARD_X = (322, 166, 10)
CARD_Y = (58, 176)

KP_KEYS = (("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9"), ("DEL", "0", "OK"))
KP_X0, KP_Y0, KP_W, KP_H, KP_DX, KP_DY = 14, 58, 72, 52, 80, 58
PNL_X, PNL_Y, PNL_W, PNL_H = 258, 58, 210, 226

BOT_X, BOT_Y, BOT_W, BOT_H, BOT_R = 36, 102, 90, 174, 18
BI_X, BI_Y, BI_W, BI_H, BI_R = BOT_X + 4, BOT_Y + 4, BOT_W - 8, BOT_H - 8, BOT_R - 4
PB_X, PB_Y, PB_W, PB_H = 152, 190, 296, 22


class UI:
    def __init__(self, app):
        self.app = app
        self.tft = app.tft
        self._th_idx = -1
        self._th = None
        self.hdr_dirty = True
        self.last_spd = -1
        self.last_tnk = -1.0
        self.last_net = None
        self.ui_sec = -1
        self.bar_px = 0
        self.bottle_px = 0
        self.slow_shown = -1
        self.cd_w = -1
        self._sv_tnk = -1.0
        self._sv_bot = -1

    def T(self):
        idx = self.app.cfg["theme"] % 4
        if idx != self._th_idx or self._th is None:
            self._th_idx = idx
            th = get_theme(idx)
            cols = self.app.cfg.get("colors") or {}
            for k in cols:
                if k in th:
                    v = cols[k]
                    th[k] = rgb(v[0], v[1], v[2])
            self._th = th
        return self._th

    def tank_color(self, pct):
        if pct < 10:
            return COL_RED
        if pct < 25:
            return COL_AMBER
        return COL_GREEN

    def draw_header(self):
        t = self.T()
        self.tft.fill_rect(0, 0, W, HDR_H, t["hdr"])
        self.tft.hline(0, HDR_H - 2, W, t["hdr_dim"])
        self.tft.hline(0, HDR_H - 1, W, t["hdr_acc"])
        self.tft.fill_circle(454, 23, 15, t["hdr_pill"], t["hdr"])
        if "a_ico" in BM:
            self.tft.draw_bm("a_ico", 454, 11, t["hdr_acc"], t["hdr_pill"], align="C")
        else:
            self.tft.draw_bm("i_drop", 454, 13, COL_WHITE, t["hdr_acc"], align="C")
        self.tft.draw_bm("title", 432, 7, t["hdr_txt"], t["hdr"], align="R")
        self.tft.txt("ATRONIX VF-01", 432, 30, t["hdr_acc"], t["hdr"], 1, "R")
        self.tft.fill_round_rect(SPD_X, 9, SPD_W, 29, 10, t["hdr_pill"], t["hdr"])
        self.tft.fill_round_rect(TNK_X, 9, TNK_W, 29, 10, t["hdr_pill"], t["hdr"])
        self.last_spd = -1; self.last_tnk = -1.0; self.last_net = None
        self.draw_speed_badge(); self.draw_tank_badge(); self.draw_wifi_icon()
        self.hdr_dirty = False

    def draw_speed_badge(self):
        spd = self.app.live_speed
        if spd == self.last_spd:
            return
        t = self.T(); pill = t["hdr_pill"]
        locked = self.app.cfg.get("pot_lock") or self.app.cfg.get("spd_mode")
        if self.last_spd < 0:
            self.tft.draw_bm("i_bolt", SPD_X + 10, 13, COL_AMBER if locked else COL_GREEN, pill, align="L")
            self.tft.fill_rect(SPD_X + 14, 34, SPD_W - 28, 2, COL_AMBER if locked else COL_GREEN)
        self.last_spd = spd
        self.tft.num_box("%d%%" % spd, SPD_X + 26, 15, SPD_W - 32, COL_WHITE, pill, "s", "C")

    def draw_tank_badge(self):
        v = round(self.app.cfg["tank_l"], 1)
        if v == self.last_tnk:
            return
        self.last_tnk = v
        t = self.T(); pill = t["hdr_pill"]
        pct = self.app.tank_pct()
        gx, gy, gw, gh = TNK_X + 10, 14, 9, 19
        fh = int(gh * pct / 100 + 0.5)
        self.tft.fill_rect(gx, gy, gw, gh - fh, t["hdr_dim"])
        self.tft.fill_rect(gx, gy + gh - fh, gw, fh, self.tank_color(pct))
        s = ("%.1f" % v) if v < 100 else ("%d" % v)
        self.tft.num_box(s + "L", TNK_X + 24, 17, TNK_W - 30, COL_WHITE, pill, "s", "C")
        if self.app.cip_due():
            self.tft.fill_circle(TNK_X + TNK_W - 6, 12, 4, COL_AMBER, pill)

    def draw_wifi_icon(self, force=False):
        st = "sta" if net_web.wifi_connected() else net_web.net_mode
        bars = 0
        if st == "sta":
            rs = net_web.get_rssi()
            bars = 3 if (rs and rs > -66) else (2 if (rs and rs > -78) else 1)
        elif st == "ap":
            bars = 2
        sig = (st, bars)
        if sig == self.last_net and not force:
            return
        self.last_net = sig
        t = self.T(); hdr = t["hdr"]
        col = COL_GREEN if st == "sta" else (COL_AMBER if st == "ap" else t["hdr_dim"])
        self.tft.fill_rect(WIFI_X, 13, 38, 22, hdr)
        self.tft.draw_bm("i_wifi", WIFI_X, 16, col, hdr, align="L")
        for b in range(3):
            bh = 5 + b * 4
            bc = col if b < bars else t["hdr_dim"]
            self.tft.fill_rect(WIFI_X + 22 + b * 5, 31 - bh, 3, bh, bc)

    def draw_footer(self, hint):
        t = self.T()
        self.tft.fill_rect(0, FOOT_Y, W, H - FOOT_Y, t["foot"])
        self.tft.hline(0, FOOT_Y, W, t["border"])
        self.tft.draw_bm(hint, W // 2, FOOT_Y + 6, t["muted"], t["foot"], align="C")

    def body(self, color=None):
        self.tft.fill_rect(0, HDR_H, W, H - HDR_H, color if color is not None else self.T()["bg"])

    def pill_btn(self, x, y, w, h, bg, key, fg, outer=None):
        self.tft.fill_round_rect(x, y, w, h, h // 2 - 2, bg, outer)
        if key in BM:
            self.tft.draw_bm(key, x + w // 2, y + (h - BM[key][1]) // 2, fg, bg, align="C")

    def draw_price(self, cx, y, price, fg, bg, size="s"):
        s = self.app.fmt_num(price)
        cur = self.app.cfg["cur_key"]
        nw = self.tft.num_width(s, size); cw = self.tft.bm_w(cur)
        tw = nw + 6 + cw
        x0 = cx - tw // 2
        lh = LINE_H[size]
        if cur in BM:
            self.tft.draw_bm(cur, x0, y + (lh - BM[cur][1]) // 2, fg, bg, align="L")
        self.tft.draw_num(s, x0 + cw + 6, y, fg, bg, size, "L")
        return tw

    def draw_volume(self, cx, y, ml, fg, ufg, bg, size="m"):
        s, unit = self.app.fmt_vol(ml)
        nw = self.tft.num_width(s, size); uw = self.tft.bm_w(unit)
        tw = nw + 8 + uw
        x0 = cx - tw // 2
        lh = LINE_H[size]
        if unit in BM:
            self.tft.draw_bm(unit, x0, y + lh - BM[unit][1], ufg, bg, align="L")
        self.tft.draw_num(s, x0 + uw + 8, y, fg, bg, size, "L")

    def draw_single_card(self, idx, shadow=False):
        t = self.T()
        x = CARD_X[idx % 3]; y = CARD_Y[idx // 3]
        sel = (idx == self.app.sel_card)
        c_bg = t["sel_bg"] if sel else t["card"]
        brd = t["sel_border"] if sel else t["border"]
        self.tft.card(x, y, CARD_W, CARD_H, 16, c_bg, brd, t["shadow"], 3 if sel else 1, t["bg"])
        if sel:
            self.tft.fill_round_rect(x + 22, y + 6, CARD_W - 44, 4, 2, t["accent"])
        cx = x + CARD_W // 2
        b_bg = t["sel_border"] if sel else t["pill"]
        b_fg = COL_WHITE if sel else t["muted"]
        if idx < 5:
            vols = self.app.cfg["volumes"]
            mv = max(1, max(vols))
            fh = 4 + min(11, max(2, int(vols[idx] * 11 / mv)))
            bx = x + 13; by = y + 12
            self.tft.fill_rect(bx + 3, by, 6, 3, t["accent"])
            self.tft.fill_rect(bx + 1, by + 3, 10, 14, t["pill"])
            self.tft.fill_rect(bx + 2, by + 16 - fh, 8, fh, t["accent"] if sel else t["milk"])
            if self.app.cfg["cups"][idx]:
                self.tft.fill_circle(x + CARD_W - 14, y + 17, 4, COL_GREEN, c_bg)
            self.draw_volume(cx, y + 26, vols[idx], t["text"], t["accent"], c_bg)
            self.tft.fill_round_rect(x + 16, y + 68, CARD_W - 32, 30, 14, b_bg, c_bg)
            self.draw_price(cx, y + 76, self.app.cfg["prices"][idx], b_fg, b_bg)
        else:
            self.tft.fill_rect(x + 14, y + 14, 8, 2, t["accent"])
            self.tft.fill_rect(x + 14, y + 14, 2, 8, t["accent"])
            self.tft.fill_rect(x + CARD_W - 22, y + 14, 8, 2, t["accent"])
            self.tft.fill_rect(x + CARD_W - 16, y + 14, 2, 8, t["accent"])
            self.tft.draw_bm("custom", cx, y + 25, t["accent"] if sel else t["text"], c_bg, align="C")
            self.tft.fill_round_rect(x + 16, y + 68, CARD_W - 32, 30, 14, b_bg, c_bg)
            self.tft.draw_bm("custom_sub", cx, y + 74, b_fg, b_bg, align="C")

    def draw_choose_full(self):
        self.body()
        for i in range(6):
            self.draw_single_card(i, shadow=True)
        self.draw_footer("h_nav")

    def draw_kp_cell(self, r, c):
        t = self.T()
        x = KP_X0 + c * KP_DX; y = KP_Y0 + r * KP_DY
        sel = (r == self.app.kp_row and c == self.app.kp_col)
        c_bg = t["sel_bg"] if sel else t["card"]
        self.tft.card(x, y, KP_W, KP_H, 12, c_bg, t["sel_border"] if sel else t["border"], None, 3 if sel else 1, t["bg"])
        val = KP_KEYS[r][c]
        if val == "DEL":
            self.tft.draw_bm("del", x + KP_W // 2, y + 16, COL_RED, c_bg, align="C")
        elif val == "OK":
            self.tft.draw_bm("ok", x + KP_W // 2, y + 16, COL_GREEN, c_bg, align="C")
        else:
            self.tft.draw_num(val, x + KP_W // 2, y + 15, t["text"], c_bg, size="m", align="C")

    def draw_kp_value(self):
        t = self.T()
        v = self.app.kp_ml()
        ok = 50 <= v <= 5000
        self.tft.num_box(self.app.kp_str or "0", PNL_X + 20, 112, PNL_W - 40,
                         t["accent"] if ok else COL_RED, t["pill"], "l", "C")
        self.tft.fill_rect(PNL_X + 6, 196, PNL_W - 12, 22, t["card"])
        if ok and self.app.kp_pm:
            self.draw_volume(PNL_X + PNL_W // 2, 197, v, t["text"], t["muted"], t["card"], "s")
        elif ok:
            self.tft.draw_bm("lbl_price", PNL_X + PNL_W - 16, 197, t["muted"], t["card"], align="R")
            self.draw_price(PNL_X + (PNL_W - 70) // 2 + 4, 199, self.app.price_for(v), t["text"], t["card"])

    def draw_kp_err(self):
        t = self.T()
        self.tft.fill_rect(PNL_X + 8, 246, PNL_W - 16, 24, t["card"])
        if "kp_rng" in BM:
            self.tft.draw_bm("kp_rng", PNL_X + PNL_W // 2, 247, COL_RED, t["card"], align="C")
            self.tft.txt(F.c("W-81"), PNL_X + 10, 252, COL_RED, t["card"], 1, "L")
        else:
            self.tft.txt(F.c("W-81") + " 50 - 5000 ML", PNL_X + PNL_W // 2, 250, COL_RED, t["card"], 2, "C")

    def draw_keypad_full(self):
        t = self.T()
        self.body()
        for r in range(4):
            for c in range(3):
                self.draw_kp_cell(r, c)
        self.tft.card(PNL_X, PNL_Y, PNL_W, PNL_H, 16, t["card"], t["accent"], None, 2, t["bg"])
        self.tft.draw_bm("enter_qty", PNL_X + PNL_W // 2, 70, t["text"], t["card"], align="C")
        self.tft.fill_round_rect(PNL_X + 14, 102, PNL_W - 28, 50, 12, t["pill"], t["card"])
        self.tft.draw_bm(self.app.cfg["cur_key"] if self.app.kp_pm else "ml", PNL_X + PNL_W // 2, 160, t["muted"], t["card"], align="C")
        self.tft.draw_bm("range", PNL_X + PNL_W // 2, 250, t["muted"], t["card"], align="C")
        self.draw_kp_value()
        self.draw_footer("h_kp")

    def draw_confirm_full(self):
        t = self.T(); crd = t["card"]
        self.body()
        self.tft.card(36, 58, 408, 228, 18, crd, t["accent"], t["shadow"], 2, t["bg"])
        self.tft.draw_bm("confirm", 240, 72, t["text"], crd, align="C")
        self.draw_volume(240, 114, self.app.target_ml, t["accent"], t["muted"], crd, "l")
        self.tft.fill_round_rect(165, 158, 150, 32, 14, t["pill"], crd)
        self.draw_price(240, 167, self.app.kp_pay or self.app.price_for(self.app.target_ml), t["text"], t["pill"])
        self.pill_btn(196, 214, 228, 50, COL_GREEN, "start_fill", COL_WHITE, crd)
        self.pill_btn(56, 214, 126, 50, t["pill"], "btn_back", t["muted"], crd)
        self.draw_footer("h_confirm")

    def draw_bottle_frame(self):
        _idle("draw_bottle_frame", self)

    def update_bottle(self, pct, now=0):
        px = int(BI_H * pct)
        t = self.T()
        if px > self.bottle_px:
            r0 = BI_H - px; r1 = BI_H - self.bottle_px + (3 if self.bottle_px else 0)
            self.tft.rr_rows(BI_X, BI_Y, BI_W, BI_H, BI_R, r0, r1, t["milk"])
            self.bottle_px = px
        if self.bottle_px > 4:
            r0 = BI_H - self.bottle_px
            self.tft.rr_rows(BI_X, BI_Y, BI_W, BI_H, BI_R, r0, r0 + 3, t["milk_hi"])
            if self.bottle_px > 16:
                self.tft.fill_rect(BI_X + 4, BI_Y + r0 + 6, 2, self.bottle_px - 12, t["milk_hi"])
            if now:
                span = max(1, BI_W - 34)
                wx = BI_X + 8 + ((now // 120) % span)
                wy = BI_Y + r0 + 1
                self.tft.fill_rect(wx, wy, 14, 2, COL_WHITE)

    def update_pbar(self, pct, color):
        seg = min(20, max(0, int(pct * 20 + 0.25)))
        if seg <= self.bar_px:
            return
        # في الواجهة العربية يمتلئ الشريط من اليمين إلى اليسار مثل باقي العناصر.
        rtl = self.app.cfg.get("lang", 0) == 0
        for s in range(self.bar_px, seg):
            sx = PB_X + 6 + ((19 - s) if rtl else s) * 14
            self.tft.fill_round_rect(sx, PB_Y + 4, 10, PB_H - 8, 3, color)
        self.bar_px = seg

    def draw_pour_full(self):
        _idle("draw_pour_full", self)
        self.bar_px = 0; self.bottle_px = 0; self.ui_sec = -1; self.slow_shown = -1
        self.pour_ui(time.ticks_ms())

    def pour_ui(self, now):
        t = self.T(); crd = t["card"]; pill = t["pill"]
        pct = min(1.0, self.app.filled_ml / max(1, self.app.target_ml))
        self.tft.num_box("%d%%" % int(pct * 100), PB_X, 104, PB_W, t["text"], crd, "l", "C")
        self.tft.num_box("%d / %d" % (int(self.app.filled_ml), self.app.target_ml),
                         PB_X + 34, 152, PB_W - 34, t["accent"], crd, "m", "C")
        col = COL_AMBER if self.app.pour_slow else COL_GREEN
        self.update_pbar(pct, col)
        self.update_bottle(pct, now)
        ph = 2 if self.app.pour_slow else (1 if self.app.soft_ms and time.ticks_diff(now, self.app.pour_start) < self.app.soft_ms else 0)
        if ph != self.slow_shown:
            self.slow_shown = ph
            if ph == 2:
                self.tft.fill_round_rect(PB_X, 224, 174, 26, 10, COL_AMBER, crd)
                self.tft.draw_bm("slow", PB_X + 87, 229, COL_WHITE, COL_AMBER, align="C")
            elif ph == 1:
                self.tft.fill_round_rect(PB_X, 224, 174, 26, 10, COL_CYAN, crd)
                self.tft.txt("SOFT START", PB_X + 87, 233, COL_NAVY, COL_CYAN, 1, "C")
            else:
                self.tft.fill_round_rect(PB_X, 224, 174, 26, 10, pill, crd)
        sec = time.ticks_diff(now, self.app.pour_start) // 1000
        if sec != self.ui_sec:
            self.ui_sec = sec
            self.tft.num_box(self.app.fmt_mmss(sec * 1000), 368, 230, 56, t["text"], pill, "s", "R")
            r = self.app.rate_ml_s(max(20, self.app.cur_pour_spd))
            if r > 0 and self.slow_shown == 0:
                eta = max(0, int((self.app.target_ml - self.app.filled_ml) / r + 0.5))
                self.tft.fill_rect(PB_X + 6, 228, 162, 18, pill)
                self.tft.txt("%.1fml/s  ETA %ds" % (r, eta), PB_X + 87, 233, t["accent"], pill, 1, "C")

    def draw_result_full(self, ok):
        _idle("draw_result_full", self, ok)
        self.cd_w = -1

    def batch_tag(self, bg, nxt):
        a = self.app
        if a.b_tot:
            n = a.b_done + nxt
            # يسار البطاقة: الجانب الأيمن محجوز لصور "جاري التعبئة"/"اكتملت" (تمتد حتى x=218).
            self.tft.txt(("%d/%d" % (n, a.b_tot)) if a.b_tot < 100000 else ("#%d" % n),
                         20, 69, self.T()["accent"], bg, 2, "L")

    def result_countdown(self, now, total_ms):
        el = min(total_ms, time.ticks_diff(now, self.app.view_ms))
        w = int(412 * (1 - el / total_ms))
        if w == self.cd_w:
            return
        t = self.T()
        if self.cd_w < 0 or w > self.cd_w:
            self.tft.fill_rect(34, 264, w, 4, t["accent"])
        self.tft.fill_rect(34 + w, 264, (self.cd_w if self.cd_w >= 0 else 412) - w, 4, t["pill"])
        self.cd_w = w

    def draw_cip_full(self):
        _idle("draw_cip_full", self)
        self.cip_ui(time.ticks_ms(), True)

    def cip_ui(self, now, force=False):
        sec = time.ticks_diff(now, self.app.cip_start) // 1000
        if sec == self.ui_sec and not force:
            return
        self.ui_sec = sec
        left = max(0, self.app.cfg["cip_min"] * 60 - sec)
        self.tft.num_box(self.app.fmt_mmss(left * 1000), 170, 210, 140, COL_WHITE, COL_CIP_2, "m", "C")

    def draw_alarm_full(self):
        _idle("draw_alarm_full", self)

    def draw_manual_full(self):
        _idle("draw_manual_full", self)
        self.ui_sec = -1
        self.manual_ui(time.ticks_ms())

    def manual_ui(self, now):
        t = self.T(); crd = t["card"]
        self.tft.num_box("%d" % int(self.app.run_ml()), 184, 162, 150, t["text"], crd, "l", "C")
        sec = time.ticks_diff(now, self.app.manual_start) // 1000
        if sec != self.ui_sec:
            self.ui_sec = sec
            left = max(0, self.app.MANUAL_MAX_MS - time.ticks_diff(now, self.app.manual_start))
            self.tft.num_box(self.app.fmt_mmss(left), 190, 212, 100, t["muted"], crd, "s", "R")

    def draw_info_full(self):
        _idle("draw_info_full", self)

    def draw_connecting(self):
        _idle("draw_connecting", self)

    def draw_splash(self, progress, app=None):
        _idle("draw_splash", self, progress, app)

    def draw_saver_full(self):
        self._sv_tnk = -1.0; self._sv_bot = -1
        _idle("draw_saver_full", self)

    def saver_ui(self, now, force=False):
        tnk = round(self.app.cfg["tank_l"], 1)
        bot = int(self.app.cfg["bottles"])
        if not force and tnk == self._sv_tnk and bot == self._sv_bot:
            return
        self._sv_tnk = tnk; self._sv_bot = bot
        pill = COL_NAVY
        pct = self.app.tank_pct()
        tcol = self.tank_color(pct)
        fh = int(110 * pct / 100)
        self.tft.fill_rect(44, 100, 24, 110 - fh, rgb(17, 26, 46))
        if fh > 2:
            self.tft.fill_rect(44, 210 - fh, 24, fh, tcol)
            self.tft.fill_rect(44, 210 - fh, 24, 2, COL_WHITE)
        self.tft.num_box("%d%%" % pct, 84, 124, 132, tcol, pill, "l", "L")
        self.tft.num_box("%.1f/%dL" % (tnk, int(self.app.cfg["tank_cap"])), 84, 174, 132, COL_WHITE, pill, "s", "L")
        self.tft.num_box("%d" % bot, 254, 124, 182, COL_CYAN, pill, "l", "L")
        self.tft.num_box(self.app.fmt_num(self.app.cfg["revenue"]), 254, 174, 120, COL_WHITE, pill, "s", "L")
        # خط الأرقام لا يحوي الحرف h، لذا تُرسم الساعات بخط النص اللاتيني.
        self.tft.fill_rect(378, 174, 58, 16, pill)
        self.tft.txt("%.1fh" % (self.app.cfg.get("pump_s", 0) / 3600.0),
                     436, 176, rgb(148, 163, 184), pill, 1, "R")
