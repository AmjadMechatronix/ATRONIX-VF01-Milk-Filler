# شاشات العرض الثانوية (الإقلاع، Digital Twin، المعلومات، الغسيل، التنبيه): تُحمَّل عند الطلب وتُحذف.
from tft_drv import rgb, BM
import net_web
import fault_codes as F
import ui_screens as U


def draw_bottle_frame(ui):
    t = ui.T()
    cx = U.BOT_X + U.BOT_W // 2
    ui.tft.fill_round_rect(cx - 18, 66, 36, 13, 4, t["accent"])
    ui.tft.fill_rect(cx - 13, 79, 26, 25, t["border"])
    ui.tft.fill_round_rect(U.BOT_X, U.BOT_Y, U.BOT_W, U.BOT_H, U.BOT_R, t["border"])
    ui.tft.fill_rect(cx - 9, 79, 18, 27, t["pill"])
    ui.tft.fill_round_rect(U.BI_X, U.BI_Y, U.BI_W, U.BI_H, U.BI_R, t["pill"])
    for q in (1, 2, 3):
        ty = U.BI_Y + (U.BI_H * q) // 4
        ui.tft.fill_rect(U.BOT_X + U.BOT_W + 3, ty, 6 if q == 2 else 4, 2, t["border"])


def draw_pour_full(ui):
    t = ui.T(); crd = t["card"]
    ui.body()
    ui.tft.card(12, 56, 456, 232, 18, crd, U.COL_GREEN, t["shadow"], 2, t["bg"])
    draw_bottle_frame(ui)
    ui.tft.fill_circle(446, 75, 5, U.COL_GREEN, crd)
    ui.tft.draw_bm("pouring", 434, 66, U.COL_GREEN, crd, align="R")
    ui.batch_tag(crd, 1)
    m_lbl = ("SEN", "TIM", "AUTO")[ui.app.src % 3]
    ui.tft.fill_round_rect(U.PB_X, 66, 54, 20, 8, t["pill"], crd)
    ui.tft.txt(m_lbl, U.PB_X + 27, 72, t["accent"], t["pill"], 1, "C")
    ui.tft.draw_bm("ml", U.PB_X + 2, 154, t["muted"], crd, align="L")
    ui.tft.fill_round_rect(U.PB_X, U.PB_Y, U.PB_W, U.PB_H, 10, t["pill"], crd)
    for s in range(20):
        ui.tft.fill_rect(U.PB_X + 6 + s * 14, U.PB_Y + 6, 10, U.PB_H - 12, t["border"])
    ui.tft.fill_round_rect(U.PB_X, 224, 174, 26, 10, t["pill"], crd)
    ui.tft.fill_round_rect(334, 224, 114, 26, 10, t["pill"], crd)
    ui.tft.draw_bm("i_clock", 442, 229, t["muted"], t["pill"], align="R")
    ui.tft.draw_bm("h_cancel", 448, 259, t["muted"], crd, align="R")


def draw_result_full(ui, ok):
    t = ui.T(); crd = t["card"]
    ui.body()
    col = U.COL_GREEN if ok else U.COL_AMBER
    ui.tft.card(12, 56, 456, 232, 18, crd, col, t["shadow"], 2, t["bg"])
    ui.tft.fill_circle(104, 158, 54, t["pill"], crd)
    ui.tft.fill_circle(104, 158, 44, col, t["pill"])
    ui.tft.draw_bm("i_check" if ok else "i_pause", 104, 142 if ok else 141, U.COL_WHITE, col, align="C")
    ui.tft.draw_bm("done" if ok else "stopped", 450, 72, col, crd, align="R")
    ui.batch_tag(crd, 0)
    shown = int(ui.app.filled_ml + 0.5)
    ui.draw_volume(318, 118, shown, t["text"], t["muted"], crd, "l")
    ui.tft.fill_round_rect(208, 166, 220, 32, 14, t["pill"], crd)
    if ok:
        ui.tft.draw_bm("lbl_price", 414, 173, t["muted"], t["pill"], align="R")
        ui.draw_price(300, 175, ui.app.pour_price, t["text"], t["pill"])
        ui.tft.draw_bm("lbl_bottles", 428, 214, t["muted"], crd, align="R")
        ui.tft.num_box("%d" % ui.app.cfg["bottles"], 214, 216, 112, t["accent"], crd, "s", "R")
    else:
        ui.draw_price(318, 175, ui.app.price_for(shown) if shown > 0 else 0, t["text"], t["pill"])
        ui.tft.draw_bm("h_cont", 318, 212, t["muted"], crd, align="C")
    ui.tft.fill_round_rect(32, 262, 416, 8, 4, t["pill"])


def draw_cip_full(ui):
    ui.body(U.COL_CIP)
    ui.tft.fill_round_rect(30, 62, 420, 220, 20, U.COL_CIP_2, U.COL_CIP)
    ui.tft.draw_bm("i_cip", 240, 74, U.COL_WHITE, U.COL_CIP_2, align="C")
    ui.tft.draw_bm("cip_title", 240, 142, U.COL_WHITE, U.COL_CIP_2, align="C")
    ui.tft.draw_bm("cip_sub", 240, 178, U.COL_CIP_T, U.COL_CIP_2, align="C")
    ui.tft.draw_bm("h_cip", 240, 250, U.COL_CIP_T, U.COL_CIP_2, align="C")
    ui.tft.txt("%d%%" % ui.app.cfg["cip_spd"], 52, 78, U.COL_CIP_T, U.COL_CIP_2, 2, "L")
    ui.tft.txt("%d MIN" % ui.app.cfg["cip_min"], 428, 78, U.COL_CIP_T, U.COL_CIP_2, 2, "R")


def draw_alarm_full(ui):
    ui.body(U.COL_RED_D)
    ui.tft.draw_bm("i_warn", 240, 64, U.COL_WHITE, U.COL_RED_D, align="C")
    ui.tft.draw_bm(ui.app.alarm_key, 240, 140, U.COL_WHITE, U.COL_RED_D, align="C")
    ui.tft.draw_bm(ui.app.alarm_sub, 240, 184, U.COL_PINK, U.COL_RED_D, align="C")
    # الرمز بحروف لاتينية: يُقرأ ويُنقل في مكالمة دعم، بخلاف الصورة العربية.
    ui.tft.txt(ui.app.alarm_code, 240, 210, U.COL_PINK, U.COL_RED_D, 2, "C")
    ui.tft.fill_round_rect(130, 230, 220, 44, 20, U.COL_RED, U.COL_RED_D)
    ui.tft.draw_bm("h_cont", 240, 243, U.COL_WHITE, U.COL_RED, align="C")


def draw_manual_full(ui):
    t = ui.T(); crd = t["card"]
    ui.body()
    col = U.COL_GREEN if ui.app.manual_hold else U.COL_AMBER
    ui.tft.card(12, 56, 456, 232, 18, crd, col, t["shadow"], 2, t["bg"])
    ui.tft.draw_bm("manual_fwd" if ui.app.manual_dir > 0 else "manual_rev", 240, 72, col, crd, align="C")
    ui.tft.draw_bm("i_arrow_l" if ui.app.manual_dir > 0 else "i_arrow_r", 240, 116, t["accent"], crd, align="C")
    ui.tft.draw_bm("ml", 150, 166, t["muted"], crd, align="L")
    ui.tft.draw_bm("i_clock", 300, 212, t["muted"], crd, align="L")
    ui.tft.draw_bm("h_manual", 240, 252, t["muted"], crd, align="C")


def draw_info_full(ui):
    t = ui.T(); crd = t["card"]
    ui.body()
    ui.tft.card(12, 56, 456, 232, 18, crd, t["border"], t["shadow"], 1, t["bg"])
    ui.tft.txt("ATRONIX VF-01 PRO", 32, 72, t["accent"], crd, 1, "L")
    ui.tft.draw_bm("info_title", 448, 66, t["text"], crd, align="R")
    rows = (98, 136, 174, 212, 250)
    for y in rows[1:]:
        ui.tft.hdots(32, y - 8, 416, 4, 4, t["border"], crd)
    ui.tft.draw_bm("lbl_tank", 448, rows[0], t["muted"], crd, align="R")
    pct = ui.app.tank_pct()
    ui.tft.fill_round_rect(240, rows[0] + 2, 146, 14, 7, t["pill"], crd)
    fw = int(142 * pct / 100)
    if fw > 4:
        ui.tft.fill_round_rect(242 + 142 - fw, rows[0] + 4, fw, 10, 5, ui.tank_color(pct))
    ui.tft.draw_num("%d%%" % pct, 32, rows[0] + 2, t["text"], crd, "s", "L")
    ui.tft.draw_num("%.1f/%dL" % (ui.app.cfg["tank_l"], int(ui.app.cfg["tank_cap"])), 92, rows[0] + 2, t["muted"], crd, "s", "L")
    ui.tft.draw_bm("lbl_bottles", 448, rows[1], t["muted"], crd, align="R")
    ui.tft.draw_num("%d" % ui.app.cfg["bottles"], 32, rows[1] + 2, t["text"], crd, "s", "L")
    ui.tft.draw_bm("lbl_sales", 448, rows[2], t["muted"], crd, align="R")
    s = ui.app.fmt_num(ui.app.cfg["revenue"])
    cw = ui.tft.bm_w(ui.app.cfg["cur_key"])
    ui.tft.draw_bm(ui.app.cfg["cur_key"], 32, rows[2], t["muted"], crd, align="L")
    ui.tft.draw_num(s, 32 + cw + 6, rows[2] + 2, t["text"], crd, "s", "L")
    ui.tft.draw_bm("lbl_net", 448, rows[3], t["muted"], crd, align="R")
    st = "sta" if net_web.wifi_connected() else net_web.net_mode
    key = "net_sta" if st == "sta" else ("net_ap" if st == "ap" else "net_off")
    col = U.COL_GREEN if st == "sta" else (U.COL_AMBER if st == "ap" else U.COL_RED)
    ui.tft.draw_bm(key, 32, rows[3], col, crd, align="L")
    ui.tft.draw_bm("lbl_dash", 448, rows[4], t["muted"], crd, align="R")
    ui.tft.draw_num(net_web.get_ip_str(), 32, rows[4] + 2, t["accent"], crd, "s", "L")
    if ui.app.cip_due() and "cip_due" in BM:
        ui.tft.draw_bm("cip_due", 240, rows[1] - 2, U.COL_AMBER, crd, align="C")
        ui.tft.txt(F.c("W-80"), 32, rows[1] + 2, U.COL_AMBER, crd, 1, "L")
    ui.draw_footer("h_info")


def draw_connecting(ui):
    t = ui.T()
    ui.tft.card(70, 112, 340, 104, 18, t["card"], t["accent"], t["shadow"], 2)
    ui.tft.draw_bm("i_wifi", 240, 126, t["accent"], t["card"], align="C")
    ui.tft.draw_bm("connecting", 240, 152, t["text"], t["card"], align="C")
    ui.tft.draw_bm("net_wait", 240, 184, t["muted"], t["card"], align="C")


def draw_splash(ui, progress, app=None):
    bg = U.COL_NAVY
    pill = rgb(22, 32, 52)
    if progress <= 0:
        ui.tft.fill(bg)
        ring = rgb(30, 58, 92)
        if "a_logo" in BM:
            ui.tft.fill_circle(240, 74, 48, ring, bg)
            ui.tft.fill_circle(240, 74, 43, pill, ring)
            ui.tft.draw_bm("a_logo", 240, 38, U.COL_CYAN, pill, align="C")
        else:
            ui.tft.fill_circle(240, 74, 44, U.COL_CYAN, bg)
            ui.tft.draw_bm("i_drop_big", 240, 44, U.COL_WHITE, U.COL_CYAN, align="C")
        ui.tft.txt("ATRONIX  VF-01 PRO", 240, 130, U.COL_WHITE, bg, 2, "C")
        ui.tft.draw_bm("title", 240, 156, U.COL_CYAN, bg, align="C")
        ui.tft.draw_bm("splash_sub", 240, 184, rgb(148, 163, 184), bg, align="C")
        ui.tft.fill_round_rect(96, 216, 288, 10, 5, pill)
        ui.tft.txt("VISION ENGINEERING  v" + ui.app.FW_VERSION, 240, 294, rgb(100, 116, 139), bg, 1, "C")
    w = int(282 * min(1.0, progress))
    if w > 0:
        ui.tft.fill_round_rect(99, 218, w, 6, 3, U.COL_CYAN)
        if w > 6:
            ui.tft.fill_rect(99 + w - 5, 219, 4, 4, U.COL_WHITE)
    checks = (("SPI", 0.0), ("FLASH", 0.25), ("WIFI", 0.70), ("IO", 0.95))
    for i, (lbl, thr) in enumerate(checks):
        x = 76 + i * 86
        ok = progress >= thr
        c = U.COL_GREEN if ok else pill
        ui.tft.fill_round_rect(x, 244, 72, 26, 8, c, bg)
        ui.tft.txt(lbl, x + 36, 253, U.COL_WHITE if ok else rgb(100, 116, 139), c, 1, "C")


def draw_saver_full(ui):
    bg = U.COL_NAVY; crd = U.COL_NAVY_C; pill = bg
    ui.tft.fill(bg)
    ui.tft.card(14, 12, 452, 272, 18, crd, U.COL_CYAN, None, 2, bg)
    ui.tft.fill_round_rect(170, 14, 140, 3, 1, U.COL_CYAN)
    ui.tft.fill_circle(44, 42, 17, pill, crd)
    if "a_ico" in BM:
        ui.tft.draw_bm("a_ico", 44, 30, U.COL_CYAN, pill, align="C")
    ui.tft.txt("ATRONIX  VF-01 PRO", 70, 34, U.COL_WHITE, crd, 2, "L")
    st = "sta" if net_web.wifi_connected() else net_web.net_mode
    ncol = U.COL_GREEN if st == "sta" else (U.COL_AMBER if st == "ap" else U.COL_RED)
    ui.tft.fill_round_rect(294, 28, 156, 26, 12, pill, crd)
    ui.tft.fill_circle(308, 41, 4, ncol, pill)
    ui.tft.txt(net_web.get_ip_str(), 318, 37, U.COL_WHITE, pill, 1, "L")
    ui.tft.hline(28, 70, 424, rgb(30, 58, 92))
    ui.tft.fill_round_rect(28, 82, 200, 144, 14, pill, crd)
    ui.tft.fill_round_rect(40, 96, 32, 118, 8, rgb(30, 58, 92), pill)
    ui.tft.fill_round_rect(42, 98, 28, 114, 6, rgb(17, 26, 46))
    for q in (1, 2, 3):
        ui.tft.fill_rect(74, 98 + (114 * q) // 4, 5, 2, rgb(71, 85, 105))
    ui.tft.draw_bm("lbl_tank", 216, 94, rgb(148, 163, 184), pill, align="R")
    ui.tft.fill_round_rect(240, 82, 210, 144, 14, pill, crd)
    ui.tft.draw_bm("lbl_bottles", 436, 94, rgb(148, 163, 184), pill, align="R")
    ui.saver_ui(0, force=True)
    if ui.app.cip_due() and "cip_due" in BM:
        bnr = rgb(66, 32, 6)
        ui.tft.fill_round_rect(28, 236, 422, 34, 10, bnr, crd)
        ui.tft.draw_bm("cip_due", 239, 242, U.COL_AMBER, bnr, align="C")
        ui.tft.txt(F.c("W-80"), 40, 247, U.COL_AMBER, bnr, 1, "L")
    else:
        ui.tft.fill_round_rect(28, 236, 422, 34, 10, pill, crd)
        ui.tft.txt("http://" + net_web.HOSTNAME + ".local   |   DIGITAL TWIN v" + ui.app.FW_VERSION,
                   239, 249, rgb(148, 163, 184), pill, 1, "C")
    if "u_wake" in BM:
        ui.tft.draw_bm("u_wake", 240, 292, U.COL_CYAN, bg, align="C")
    else:
        ui.tft.txt("PRESS ANY KEY TO WAKE", 240, 294, U.COL_CYAN, bg, 2, "C")
