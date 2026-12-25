import gc
import math
import os
import time
import json
from machine import Pin, SPI, PWM, ADC, Timer
try:
    import micropython
    micropython.alloc_emergency_exception_buf(128)
except Exception:
    pass

gc.collect()
import tft_drv
gc.collect()
import net_web
gc.collect()
import ui_screens
gc.collect()
import fault_codes

# ترقيم دلالي (SemVer): MAJOR عند كسر التوافق — تغيير رجل أو مخطط إعداد
# جديد؛ MINOR عند ميزة؛ PATCH عند إصلاح. يظهر على شاشة الانتظار وفي /api
# لأن أول سؤال في أي دعم فني هو: أي إصدار عندك؟
FW_VERSION = "7.2.0"
DEFAULT_THEME = 0
CFG_SCHEMA = 6
ONE_TOUCH_START = True

# كل الأرقام من pins.py — المصدر الوحيد. عدّل هناك لا هنا.
import pins

PIN_TFT_MISO = pins.TFT_MISO
PIN_TFT_MOSI = pins.TFT_MOSI
PIN_TFT_SCK  = pins.TFT_SCK
PIN_TFT_CS   = pins.TFT_CS
PIN_TFT_DC   = pins.TFT_DC
PIN_TFT_RST  = pins.TFT_RST
SCREEN_ROT   = pins.SCREEN_ROT
SPI_BAUD     = pins.SPI_BAUD

PIN_BTN_BACK  = pins.BTN_BACK
PIN_BTN_UP    = pins.BTN_UP
PIN_BTN_RIGHT = pins.BTN_RIGHT
PIN_BTN_DOWN  = pins.BTN_DOWN
PIN_BTN_LEFT  = pins.BTN_LEFT
PIN_BTN_OK    = pins.BTN_OK

PIN_RPWM     = pins.RPWM
PIN_LPWM     = pins.LPWM
PIN_MOTOR_EN = pins.MOTOR_EN

PIN_FLOW     = pins.FLOW
PIN_POT      = pins.POT
PIN_LAMP_RUN = pins.LAMP_RUN
PIN_LAMP_ALM = pins.LAMP_ALM

DRY_RUN_START_MS = 6000
DRY_RUN_MS       = 3500
SETTLE_MS        = 450
DONE_SHOW_MS     = 4000
STOP_SHOW_MS     = 4000
MANUAL_MAX_MS    = 60000
CIP_MAX_MS       = 20 * 60 * 1000
INFO_IDLE_MS     = 30000
SLOW_SPEED_PCT   = 45
SLOW_MIN_SPEED   = 25
HOLD_PUMP_MS     = 350
BTN_DEBOUNCE_MS  = 45
BTN_LOCK_MS      = 170
# تأخير أول تكرار عند الضغط المطوّل. كان 420ms، وهو أقصر من ضغطة متعمّدة
# على زر صلب، فكانت الضغطة الواحدة تنزل خطوتين في القوائم. 700ms هو
# التأخير المعتاد في لوحات المفاتيح: لا يبدأ التكرار إلا بإمساك واضح.
BTN_REPEAT_DELAY_MS = 700
BTN_REPEAT_MS       = 160
USE_WDT          = True
WDT_GRACE_MS     = 15000

# طريقة حساب الكمية:
#   0 = حساس التدفق فقط
#   1 = بالزمن وسرعة المضخة فقط (بدون حساس)
#   2 = تلقائي: الحساس، وإذا لم يرسل نبضات خلال AUTO_SWITCH_MS ينتقل للزمن
METER_SENSOR, METER_TIME, METER_AUTO = 0, 1, 2
AUTO_SWITCH_MS   = 1500
AUTO_MIN_PULSES  = 5
TIME_MIN_OVER    = 5     # في وضع الزمن لا تنزل السرعة عن (المنطقة الميتة + 5%)

CFG_FILE = "config.json"
STAT_FILE = "stats.json"
STAT_KEYS = ("tank_l", "bottles", "revenue", "day_in", "vol_cnt", "cust_cnt", "cust_ml", "pump_s", "cip_l")
WIFI_MEM_MIN = 4500      # أقل ذاكرة نظام مسموحة لـ Wi‑Fi قبل إعادة تشغيل وقائية
WIFI_FILE = "wifi.txt"
CURRENCIES = ("cur_yer", "cur_sar", "cur_aed", "cur_usd")

V_CHOOSE, V_KEYPAD, V_CONFIRM, V_POUR, V_DONE, V_CIP, V_ALARM, V_INFO, V_MANUAL, V_STOPPED = range(10)

# رموز الأعطال كلها في fault_codes.py، ومعها نصوصها العربية، لأن الوثيقة
# ATX-VF01-FC-001 تُقابَل سطراً بسطر مع وحدة واحدة لا مع نصوص متناثرة.
ALARM_CODES = fault_codes.ALARM
ALARM_UNKNOWN = fault_codes.UNKNOWN
# شاشات الإعدادات (رمز العامل/المهندس) في وحدة ui_set تُحمَّل عند الحاجة فقط
V_PIN, V_MENU, V_CUPS, V_CUPCAL, V_MILK, V_QTY, V_LPRICE, V_WASH = range(10, 18)
V_LIST, V_VOLS, V_DIAG, V_WIFI, V_OSK, V_ADMPIN = range(18, 24)
V_SAVER, V_LOG, V_REPORT = 24, 25, 26
HOLD_QTY_MS = 700        # ضغط مطوّل على موافق فوق عبوة = شاشة العدد والفارق الزمني
ST_NAMES = ("جاهز", "كمية", "تأكيد", "تعبئة", "انتهى", "غسيل CIP", "تنبيه", "معلومات", "يدوي", "متوقف")
IDLE_VIEWS = (V_CHOOSE, V_INFO, V_KEYPAD, V_CONFIRM, V_SAVER)

def _drop(name):
    import sys
    sys.modules.pop(name, None)
    gc.collect()

class SmartBtn:
    def __init__(self, gpio, repeat=False):
        self.pin = Pin(gpio, Pin.IN, Pin.PULL_UP)
        time.sleep_ms(5)
        self.idle = self.pin.value()
        self.last = self.idle
        self.stable = self.idle
        self.t = time.ticks_ms()
        self.pressed = False
        self.released = False
        self.down_ms = 0
        self.repeat = repeat
        self.next_rep = 0
        self.lock_until = 0

    @property
    def is_held(self):
        return self.stable != self.idle

    def update(self, now):
        self.pressed = False
        self.released = False
        r = self.pin.value()
        if r != self.last:
            self.t = now
            self.last = r
        if time.ticks_diff(now, self.t) >= BTN_DEBOUNCE_MS and r != self.stable:
            self.stable = r
            if r != self.idle:
                if time.ticks_diff(now, self.lock_until) >= 0:
                    self.pressed = True
                    self.down_ms = now
                    self.next_rep = time.ticks_add(now, BTN_REPEAT_DELAY_MS)
                    self.lock_until = time.ticks_add(now, BTN_LOCK_MS)
            else:
                self.released = True
        elif self.repeat and self.stable != self.idle and time.ticks_diff(now, self.next_rep) >= 0:
            self.pressed = True
            self.next_rep = time.ticks_add(now, BTN_REPEAT_MS)

class _Lamp:
    """لمبة بمنطق قابل للقلب. .value(1) تعني (أضئ) مهما كان المستوى
    الذي يحتاجه العتاد، فموديول ريلاي يعمل بالمنخفض يصبح تغيير علم واحد
    في pins.py بدل مطاردة كل نداء في الفيرموير."""
    __slots__ = ("pin", "inv", "on")

    def __init__(self, gpio, invert):
        self.inv = invert
        self.on = 0
        self.pin = Pin(gpio, Pin.OUT, value=1 if invert else 0)

    def value(self, v=None):
        if v is None:
            return self.on
        self.on = 1 if v else 0
        self.pin.value((0 if self.on else 1) if self.inv else self.on)
        return None


class SmartMilkApp:
    FW_VERSION = FW_VERSION
    MANUAL_MAX_MS = MANUAL_MAX_MS
    V_CHOOSE = V_CHOOSE

    def __init__(self, spi=None):
        self.cfg = {}
        self.time_offset = 0
        self.stats_dirty = False
        self.stats_dirty_ms = 0
        self._pour_unsaved = 0
        self._ev_q = []
        gc.collect()
        self.spi = spi or SPI(2, baudrate=SPI_BAUD, polarity=0, phase=0,
                              sck=Pin(PIN_TFT_SCK), mosi=Pin(PIN_TFT_MOSI), miso=Pin(PIN_TFT_MISO))
        self.tft = tft_drv.ILI9488(self.spi, cs=Pin(PIN_TFT_CS), dc=Pin(PIN_TFT_DC),
                                   rst=Pin(PIN_TFT_RST), rotation=SCREEN_ROT, baudrate=SPI_BAUD)
        self.load_cfg()
        try:
            tft_drv.load_assets()
        except Exception as e:
            print("assets.bin error:", e)
        gc.collect()
        self.ui = ui_screens.UI(self)

        self.rpwm = PWM(Pin(PIN_RPWM), freq=pins.PWM_FREQ, duty=0)
        self.lpwm = PWM(Pin(PIN_LPWM), freq=pins.PWM_FREQ, duty=0)
        self.motor_en = Pin(PIN_MOTOR_EN, Pin.OUT, value=0)
        self.lamp_run = _Lamp(PIN_LAMP_RUN, pins.LAMP_ACTIVE_LOW)
        self.lamp_alm = _Lamp(PIN_LAMP_ALM, pins.LAMP_ACTIVE_LOW)
        self.pot = ADC(Pin(PIN_POT))
        self.pot.atten(ADC.ATTN_11DB)
        self.pot_raw = 0
        self._pot_anchor = -100
        self._duty_r = -1; self._duty_l = -1
        self.buz_pin = None; self.float_pin = None; self.cup_pin = None
        self.buz_off_ms = 0
        self.init_io()

        self.src = METER_TIME if PIN_FLOW < 0 else METER_SENSOR
        self.auto_meter = False; self.seen_flow = False
        self.est_ml = 0.0; self.est_a = 0.0; self.est_ts = 0.0
        self.est_last = time.ticks_ms(); self.est_spd = 0
        self.t_armed = False; self.t_fired = False; self.t_stop_ms = 0
        self.last_run = None
        self.fix_spd = 0; self.run_ms = 0; self.pending_reboot = 0
        self.soft_ms = 0
        try:
            self.stop_tmr = Timer(0)
        except Exception as e:
            print("Timer:", e); self.stop_tmr = None

        self.pulse_count = 0
        self.last_flow_irq_ms = 0
        self.pour_armed = False
        self.stop_pulses = 1 << 29
        if PIN_FLOW >= 0:
            self.flow_pin = Pin(PIN_FLOW, Pin.IN, Pin.PULL_UP) if PIN_FLOW < 34 else Pin(PIN_FLOW, Pin.IN)
            try:
                self.flow_pin.irq(trigger=Pin.IRQ_RISING, handler=self._flow_isr, hard=True)
            except Exception:
                self.flow_pin.irq(trigger=Pin.IRQ_RISING, handler=self._flow_isr)
        else:
            self.flow_pin = None

        self.b_back  = SmartBtn(PIN_BTN_BACK)
        self.b_up    = SmartBtn(PIN_BTN_UP, True)
        self.b_right = SmartBtn(PIN_BTN_RIGHT, True)
        self.b_down  = SmartBtn(PIN_BTN_DOWN, True)
        self.b_left  = SmartBtn(PIN_BTN_LEFT, True)
        self.b_ok    = SmartBtn(PIN_BTN_OK)
        self.btns = (self.b_back, self.b_up, self.b_right, self.b_down, self.b_left, self.b_ok)

        self.wdt = None; self.wdt_armed = False
        self.view = V_CHOOSE; self.sel_card = 1; self.kp_row = 0; self.kp_col = 0; self.kp_str = "500"
        self.target_ml = 250; self.filled_ml = 0.0; self.live_speed = 75; self.spd_f = 75.0
        self.cip_active = False; self.cip_start = 0
        self.alarm_key = "low_tank"; self.alarm_sub = "refill_hint"; self.alarm_blink = 0
        self.alarm_code = ALARM_CODES["low_tank"]
        self.pour_phase = 0; self.pour_start = 0; self.last_pulse_ms = 0; self.last_pulse_snap = 0
        self.settle_ms = 0; self.pour_slow = False; self.cur_pour_spd = -1; self.pour_price = 0
        self.view_ms = 0; self.last_act_ms = time.ticks_ms()
        self.manual_dir = 0; self.manual_start = 0; self.manual_hold = False
        self.manual_target_ml = 0; self.manual_stop_pulses = 0
        self.back_hold_armed = False
        self.pending_wifi_reconnect = False; self.pending_ap = False; self.pending_redraw = False
        self.ui_last = 0; self.boot_ms = 0
        self.prof = None; self.prof_t2 = 0; self._ui_set = None
        self.role = 0; self.pin_fail = 0; self.pin_lock = 0
        self.kp_pm = 0; self.kp_pay = 0; self.ok_armed = False
        self.b_tot = 0; self.b_done = 0; self.b_gap = 3000
        self._rst_combo_ms = 0; self._rst_wait_rel = False

    def init_io(self):
        pb = int(self.cfg.get("pin_buz", -1))
        pf = int(self.cfg.get("pin_float", -1))
        pc = int(self.cfg.get("pin_cup", -1))
        try:
            self.buz_pin = Pin(pb, Pin.OUT, value=0) if pb >= 0 else None
        except Exception:
            self.buz_pin = None
        # GPIO34-39 دخل فقط ولا شدّ داخلي فيها: الشدّ يأتي بمقاومة 10k خارجية.
        self.float_pin = self._in_pin(pf)
        self.cup_pin = self._in_pin(pc)

    @staticmethod
    def _in_pin(p):
        if p < 0:
            return None
        try:
            return Pin(p, Pin.IN, Pin.PULL_UP) if p < 34 else Pin(p, Pin.IN)
        except Exception as e:
            print("in_pin", p, e)
            return None

    def beep(self, ms=18):
        if self.buz_pin is not None and self.cfg.get("buz_on", 1):
            try:
                self.buz_pin.value(1)
                self.buz_off_ms = time.ticks_add(time.ticks_ms(), ms)
            except Exception:
                pass

    def _float_low(self):
        return self.float_pin is not None and self.float_pin.value() == 0

    def _cup_missing(self):
        return self.cup_pin is not None and self.cup_pin.value() != 0

    def now_ts(self):
        up = max(0, time.ticks_diff(time.ticks_ms(), self.boot_ms) // 1000)
        return self.time_offset + up if self.time_offset > 0 else up

    def _queue_ev(self, etype, val=0.0, msg=""):
        if len(self._ev_q) >= 12:
            self._ev_q.pop(0)
        self._ev_q.append((self.now_ts(), etype, val, msg))

    def _flush_logs(self):
        if not self._ev_q:
            return
        q = self._ev_q
        self._ev_q = []
        try:
            import ops_log
            for item in q:
                ops_log.log_event(item[0], item[1], item[2], item[3])
        except Exception as e:
            print("log flush:", e)
        finally:
            _drop("ops_log")

    def _clamp(self, val, lo, hi, fb):
        try:
            v = float(val)
            if v != v:
                return fb
            return max(lo, min(hi, v))
        except Exception:
            return fb

    def normalize_cfg(self):
        import cfg_util
        r = cfg_util.normalize(self)
        _drop("cfg_util")
        return r

    def _apply_net_cfg(self):
        net_web.AP_SSID = self.cfg.get("ap_ssid", "ATRONIX-VF01")
        net_web.AP_PASS = self.cfg.get("ap_pass", "")

    def load_cfg(self):
        import cfg_util
        cfg_util.load_all(self)
        _drop("cfg_util")

    def _atomic_write(self, path, data_obj):
        try:
            tmp = path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(data_obj, f)
            try:
                os.remove(path)
            except Exception:
                pass
            os.rename(tmp, path)
            return True
        except Exception as e:
            print("save", path, e)
            return False

    def save_cfg(self):
        static_cfg = {k: self.cfg[k] for k in self.cfg if k not in STAT_KEYS}
        return self._atomic_write(CFG_FILE, static_cfg)

    def save_stats(self, force=False):
        self.stats_dirty = True
        self.stats_dirty_ms = time.ticks_ms()
        if not force and self._pour_unsaved < 5:
            return True
        self._pour_unsaved = 0
        self.stats_dirty = False
        stats_obj = {k: self.cfg[k] for k in STAT_KEYS if k in self.cfg}
        ok = self._atomic_write(STAT_FILE, stats_obj)
        self._flush_logs()
        return ok

    def save_verify(self, key):
        target = STAT_FILE if key in STAT_KEYS else CFG_FILE
        ok = self.save_stats(force=True) if target == STAT_FILE else self.save_cfg()
        if not ok:
            return False
        try:
            with open(target, "r") as f:
                d = json.load(f)
            ok = d.get(key) == self.cfg[key]
            d = None
            gc.collect()
            return ok
        except Exception as e:
            print("verify:", e)
            return False

    # ---------- شاشات الإعدادات (تُحمَّل عند الدخول وتُحذف عند الخروج) ----------
    def _uis(self):
        m = self._ui_set
        if m is None:
            self.tft._luts.clear()
            gc.collect()
            import ui_set as m
            self._ui_set = m
        return m

    def uis_free(self):
        if self._ui_set is not None and hasattr(self._ui_set, "cleanup"):
            try:
                self._ui_set.cleanup()
            except Exception:
                pass
        self._ui_set = None
        self.ui._th = None
        self.tft._luts.clear()
        import sys
        for k in ("ui_set", "ui_a", "ui_menu", "ui_m", "ui_b", "ui_c", "ui_d", "ui_dcfg", "ui_e", "ui_f", "ui_w"):
            sys.modules.pop(k, None)
        gc.collect()

    # ---------- تعبئة العبوة المعايرة: سريع ثم بطيء للرغوة، بالزمن ----------
    def _cup_prof(self):
        i = self.sel_card; v = self.target_ml
        if i < 5:
            if v == self.cfg["volumes"][i]:
                e = self.cfg["cups"][i]
                if e and e[5] == v:
                    return e
            return None
        c = self.cfg["cust"]
        if not c:
            return None
        f = c[2] * v / 1000.0
        return [c[0], max(50, int(c[1] + f * c[4] / 100)), c[3],
                int(f * (100 - c[4]) / 100 * c[5] / 1000), c[4], v]

    def _prof_isr(self, t):
        if not self.t_armed or self.prof is None or self.prof_t2:
            return
        pf = self.prof
        self._duty(int(pf[2] * 10.23), 0)
        self.prof_t2 = time.ticks_ms()
        self.pour_slow = True
        try:
            self.stop_tmr.init(mode=Timer.ONE_SHOT, period=max(1, pf[3]), callback=self._tmr_isr)
        except Exception:
            self._tmr_isr(None)

    def _prof_arm(self):
        pf = self.prof
        self.t_armed = True; self.t_fired = False; self.prof_t2 = 0
        if self.stop_tmr is None:
            return
        try:
            self.stop_tmr.init(mode=Timer.ONE_SHOT, period=max(1, pf[1]),
                               callback=self._prof_isr if pf[3] > 0 else self._tmr_isr)
        except Exception as e:
            print("prof tmr:", e)

    def _prof_ml(self):
        pf = self.prof; v = self.target_ml
        if self.t_fired:
            return float(v)
        now = time.ticks_ms()
        if pf[3] <= 0:
            return v * min(1.0, time.ticks_diff(now, self.pour_start) / pf[1])
        p = pf[4] / 100.0
        if not self.prof_t2:
            return v * p * min(1.0, time.ticks_diff(now, self.pour_start) / pf[1])
        return v * p + v * (1.0 - p) * min(1.0, time.ticks_diff(now, self.prof_t2) / pf[3])

    def feed(self):
        if self.wdt is not None:
            try:
                self.wdt.feed()
            except Exception:
                pass

    def _flow_isr(self, p):
        now = time.ticks_ms()
        if time.ticks_diff(now, self.last_flow_irq_ms) >= 2:
            self.pulse_count += 1
            self.last_flow_irq_ms = now
            if self.pour_armed and self.pulse_count >= self.stop_pulses:
                self.motor_en.value(0)

    def pulses_to_ml(self, p):
        return p * 1000.0 / self.cfg["cal_k"]

    def _duty(self, r, l):
        if r != self._duty_r:
            self.rpwm.duty(r); self._duty_r = r
        if l != self._duty_l:
            self.lpwm.duty(l); self._duty_l = l

    # ---------- القياس بالزمن وسرعة المضخة ----------
    def _model_rate(self, spd):
        d = self.cfg["t_dead"]
        if spd <= d:
            return 0.0
        return self.cfg["t_ml_s"] * (spd - d) / (100.0 - d)

    def _tab_interp(self, spd, col):
        pts = [(e[0], e[col]) for e in self.cfg["spd_tab"] if col == 1 or e[col] > 0]
        if not pts:
            return None
        if len(pts) == 1:
            s0, v0 = pts[0]
            if col != 1:
                return v0 * spd / s0
            m0 = self._model_rate(s0)
            return self._model_rate(spd) * (v0 / m0) if m0 > 0 else v0 * spd / s0
        i = 0
        while i < len(pts) - 2 and spd > pts[i + 1][0]:
            i += 1
        (s0, v0), (s1, v1) = pts[i], pts[i + 1]
        v = v0 + (v1 - v0) * (spd - s0) / (s1 - s0) if s1 != s0 else v0
        return max(0.0, v)

    def rate_ml_s(self, spd):
        r = None
        if self.cfg["spd_tab"]:
            r = self._tab_interp(spd, 1)
        if r is None:
            r = self._model_rate(spd)
        hk = self.cfg.get("head_k", 0.0)
        if hk > 0 and r > 0:
            frac = max(0.0, min(1.0, self.cfg["tank_l"] / max(0.1, self.cfg["tank_cap"])))
            r = r * (1.0 - (1.0 - frac) * (hk / 100.0))
        return max(0.0, r)

    def rpm_at(self, spd):
        v = self._tab_interp(spd, 2)
        return round(v, 1) if v is not None else 0

    def _meter_int(self, now):
        end = self.t_stop_ms if self.t_fired else now
        dt = time.ticks_diff(end, self.est_last)
        if dt > 0:
            if self.est_spd > 0:
                s = dt / 1000.0
                self.est_ml += self.rate_ml_s(self.est_spd) * s
                self.est_a += self.est_spd * s
                self.est_ts += s
            self.est_last = end
        if self.t_fired:
            self.est_spd = 0

    def _set_spd(self, spd):
        self._meter_int(time.ticks_ms())
        self.est_spd = spd

    def meter_reset(self, src):
        self._tmr_cancel()
        self.src = src
        self.est_ml = 0.0; self.est_a = 0.0; self.est_ts = 0.0
        self.est_last = time.ticks_ms(); self.est_spd = 0
        self.t_fired = False
        self.prof = None

    def run_ml(self):
        if self.prof is not None:
            return self._prof_ml()
        if self.src == METER_TIME:
            self._meter_int(time.ticks_ms())
            return self.est_ml
        return self.pulses_to_ml(self.pulse_count)

    def _pour_speed(self, spd):
        if self.fix_spd:
            return self.fix_spd
        if self.src == METER_TIME:
            if self.cfg["spd_tab"]:
                spd = max(spd, self.cfg["spd_tab"][0][0])
            else:
                spd = max(spd, int(self.cfg["t_dead"] + 0.5) + TIME_MIN_OVER)
        return int(max(0, min(100, spd)))

    def _apply_soft_spd(self, target_spd, el_ms):
        sm = self.soft_ms
        if sm <= 0 or el_ms >= sm or self.pour_slow or self.prof is not None:
            return target_spd
        s_min = max(20, int(self.cfg["t_dead"] + 5))
        if target_spd <= s_min:
            return target_spd
        sp = s_min + int((target_spd - s_min) * max(0, el_ms) / sm)
        sp = min(target_spd, (sp // 5) * 5)
        return max(s_min, sp)

    def _tmr_isr(self, t):
        if self.t_armed:
            self.motor_en.value(0)
            self.t_stop_ms = time.ticks_ms()
            self.t_fired = True
            self.t_armed = False

    def _tmr_cancel(self):
        self.t_armed = False
        if self.stop_tmr is not None:
            try:
                self.stop_tmr.deinit()
            except Exception:
                pass

    def _time_plan(self, stop_ml, now):
        self._meter_int(now)
        r = self.rate_ml_s(self.est_spd)
        if r <= 0 or self.stop_tmr is None:
            return
        rem = (stop_ml - self.est_ml) * 1000.0 / r
        self._tmr_cancel()
        self.t_armed = True
        if rem <= 1:
            self._tmr_isr(None)
            return
        try:
            self.stop_tmr.init(mode=Timer.ONE_SHOT, period=int(rem), callback=self._tmr_isr)
        except Exception as e:
            self.t_armed = False
            print("tmr:", e)

    def pump_fwd(self, spd):
        spd = int(max(0, min(100, spd)))
        self._set_spd(spd)
        self._duty(int(spd * 10.23), 0)
        self.motor_en.value(1); self.lamp_run.value(1)

    def pump_rev(self, spd):
        self._set_spd(0)
        self._duty(0, int(max(0, min(100, spd)) * 10.23))
        self.motor_en.value(1); self.lamp_run.value(1)

    def pump_stop(self):
        was_on = self.motor_en.value() or self._duty_r or self._duty_l
        self.pour_armed = False
        self._tmr_cancel()
        self._set_spd(0)
        self._duty(0, 0)
        brk = int(self.cfg.get("brake_ms", 40))
        if was_on and brk > 0:
            self.motor_en.value(1)
            time.sleep_ms(min(150, brk))
        self.motor_en.value(0)
        self.lamp_run.value(0)

    def tank_pct(self):
        return max(0, min(100, int(self.cfg["tank_l"] * 100 / max(0.1, self.cfg["tank_cap"]) + 0.5)))

    def cip_due(self):
        lim = self.cfg.get("cip_int_l", 0)
        return lim > 0 and self.cfg.get("cip_l", 0.0) >= lim

    def fmt_num(self, v):
        v = float(v)
        if abs(v - round(v)) < 0.005:
            return "%d" % int(round(v))
        s = "%.2f" % v
        return s[:-1] if s.endswith("0") else s

    def fmt_vol(self, ml):
        if ml >= 1000 and ml % 100 == 0:
            return self.fmt_num(ml / 1000.0), "liter"
        return "%d" % ml, "ml"

    def fmt_mmss(self, ms):
        s = max(0, ms // 1000)
        return "%02d:%02d" % (s // 60, s % 60)

    def price_for(self, ml):
        lp = self.cfg["l_price"]
        if lp > 0:
            v = lp * ml / 1000.0
            return int(v + 0.5) if lp == int(lp) and v >= 10 else round(v, 2)
        vols = self.cfg["volumes"]; prs = self.cfg["prices"]
        best = 0; bd = 1 << 30
        for i in range(5):
            if vols[i] == ml:
                return prs[i]
            d = abs(vols[i] - ml)
            if d < bd:
                bd = d; best = i
        v = prs[best] * ml / max(1, vols[best])
        for p in prs:
            if p != int(p):
                return round(v, 2)
        return round(v)

    def read_speed(self):
        if self.cfg.get("pot_lock", 0) and hasattr(self, "live_speed"):
            return self.live_speed
        s = 0
        for _ in range(8):
            s += self.pot.read()
        raw = max(0, min(4095, s >> 3))
        if abs(raw - self._pot_anchor) < 22 and raw not in (0, 4095):
            raw = self._pot_anchor
        else:
            self._pot_anchor = raw
        self.pot_raw = raw
        # تعويض لا خطية محول ESP32 ADC1 فوق ~2.5V (2800)
        if raw <= 2800:
            norm = raw * 0.72 / 2800.0
        else:
            norm = 0.72 + (raw - 2800) * 0.28 / 1295.0
        norm = max(0.0, min(1.0, norm))
        # تصحيح انحناء المقاومة المتغيرة. مقاومة لوغاريتمية (مطبوع عليها A)
        # تبقى شبه ثابتة طوال الدوران ثم تقفز في آخره — وهي شكوى شائعة.
        # pot_curve=1 يفرد ذلك الانحناء: ln(1+80x)/ln(81) تعطي 50% عند دوران
        # نصفي بدل 10%. الأصحّ عتادًا استبدالها بخطية (B)، وهذا تصحيح لمن
        # لا يستطيع. 0 = خطية بلا تصحيح (الافتراضي).
        if self.cfg.get("pot_curve", 0) == 1 and norm > 0.0:
            norm = math.log(1.0 + 80.0 * norm) / 4.3944
            norm = max(0.0, min(1.0, norm))
        return int(20 + norm * 80.0 + 0.5)

    def kp_ml(self):
        v = self.kp_value()
        if self.kp_pm:
            lp = self.cfg["l_price"]
            return int(v * 1000 / lp + 0.5) if lp > 0 else 0
        return v

    def kp_value(self):
        try:
            return int(self.kp_str) if self.kp_str else 0
        except Exception:
            return 0

    def set_view(self, v):
        if (v < V_PIN or v == V_SAVER) and v != V_INFO and self._ui_set is not None:
            self.role = 0
            self.uis_free()
        prev = self.view
        self.view = v
        self.view_ms = time.ticks_ms()
        if v != V_SAVER:
            self.last_act_ms = self.view_ms
        if v == V_SAVER:
            self.ui.draw_saver_full()
            gc.collect()
            return
        if self.ui.hdr_dirty or prev == V_SAVER:
            self.ui.draw_header()
        else:
            self.ui.draw_tank_badge(); self.ui.draw_wifi_icon()
        if v == V_CHOOSE:
            self.ui.draw_choose_full()
        elif v == V_KEYPAD:
            self.ui.draw_keypad_full()
        elif v == V_CONFIRM:
            self.ui.draw_confirm_full()
        elif v == V_POUR:
            self.ui.draw_pour_full()
        elif v == V_DONE:
            self.ui.draw_result_full(True)
        elif v == V_STOPPED:
            self.ui.draw_result_full(False)
        elif v == V_CIP:
            self.ui.draw_cip_full()
        elif v == V_ALARM:
            self.ui.draw_alarm_full()
        elif v == V_INFO:
            self.ui.draw_info_full()
        elif v == V_MANUAL:
            self.ui.draw_manual_full()
        elif v >= V_PIN:
            self._uis().draw(self, v)
        gc.collect()

    def raise_alarm(self, key, sub):
        self.pump_stop()
        self.b_tot = 0
        self.alarm_key = key; self.alarm_sub = sub
        self.alarm_code = ALARM_CODES.get(key, ALARM_UNKNOWN)
        self.lamp_alm.value(1)
        print("ALARM", self.alarm_code, key)
        self._queue_ev("ALARM", self.cfg["tank_l"], self.alarm_code + " " + key)
        self.save_stats(force=True)
        self.beep(120)
        self.set_view(V_ALARM)

    def deduct_tank(self, ml):
        if ml > 0:
            self.cfg["tank_l"] = round(max(0.0, self.cfg["tank_l"] - ml / 1000.0), 3)

    def start_pour(self):
        if self._float_low() or self.cfg["tank_l"] < (self.target_ml / 1000.0):
            self.raise_alarm("low_tank", "refill_hint")
            return
        if self._cup_missing():
            self.raise_alarm("no_bottle" if "no_bottle" in tft_drv.BM else "dry_run", "refill_hint")
            return
        self.beep(20)
        self.pour_price = self.kp_pay if (self.kp_pay and self.sel_card == 5) else self.price_for(self.target_ml)
        pf = self._cup_prof()
        self.seen_flow = False
        if pf:
            self.pour_armed = False
            self.pulse_count = 0; self.filled_ml = 0.0; self.stop_pulses = 1 << 29
            self.meter_reset(METER_TIME); self.auto_meter = False
            self.pour_phase = 1; self.pour_slow = False
            self.soft_ms = 0
            self.cur_pour_spd = pf[0]
            self.set_view(V_POUR)
            now = time.ticks_ms()
            self.pour_start = self.last_pulse_ms = now; self.last_pulse_snap = 0
            self.prof = pf
            self.pump_fwd(pf[0])
            self._prof_arm()
            return
        stop_ml = max(self.target_ml * 0.5, self.target_ml - self.cfg["comp_ml"])
        self.pour_armed = False
        self.pulse_count = 0; self.filled_ml = 0.0
        self.stop_pulses = max(1, int(stop_ml * self.cfg["cal_k"] / 1000.0 + 0.5))
        mode = METER_TIME if PIN_FLOW < 0 else self.cfg["meter"]
        self.meter_reset(METER_TIME if mode == METER_TIME else METER_SENSOR)
        self.auto_meter = (mode == METER_AUTO)
        self.pour_phase = 1; self.pour_slow = False
        self.soft_ms = self.cfg.get("soft_ms", 220)
        base_spd = self._pour_speed(self.live_speed)
        self.cur_pour_spd = self._apply_soft_spd(base_spd, 0)
        self.set_view(V_POUR)
        now = time.ticks_ms()
        self.pour_start = self.last_pulse_ms = now; self.last_pulse_snap = 0
        self.pour_armed = (self.src == METER_SENSOR)
        self.pump_fwd(self.cur_pour_spd)
        if self.src == METER_TIME:
            self._time_plan(self.target_ml, now)

    def _remember_run(self, ml):
        self.last_run = {"src": self.src, "ml": round(ml, 1), "a": self.est_a,
                         "t": self.est_ts, "p": self.pulse_count, "fix": self.fix_spd}

    def finish_pour(self, completed):
        self.pump_stop()
        el_s = max(0, time.ticks_diff(time.ticks_ms(), self.pour_start) // 1000)
        self.pour_phase = 0
        self.filled_ml = self.run_ml()
        self._remember_run(self.filled_ml)
        self.prof = None
        self.deduct_tank(self.filled_ml)
        self.cfg["pump_s"] = int(self.cfg.get("pump_s", 0)) + el_s
        self.cfg["cip_l"] = round(float(self.cfg.get("cip_l", 0.0)) + self.filled_ml / 1000.0, 2)
        if completed:
            if self.src == METER_SENSOR:
                err = self.filled_ml - self.target_ml
                comp = self.cfg["comp_ml"] + 0.5 * err
                self.cfg["comp_ml"] = round(max(0.0, min(200.0, self.target_ml * 0.25, comp)), 1)
            self.cfg["bottles"] += 1
            self.cfg["revenue"] = round(self.cfg["revenue"] + self.pour_price, 2)
            if self.sel_card < 5 and self.target_ml == self.cfg["volumes"][self.sel_card]:
                self.cfg["vol_cnt"][self.sel_card] += 1
            else:
                self.cfg["cust_cnt"] = int(self.cfg.get("cust_cnt", 0)) + 1
                self.cfg["cust_ml"] = int(self.cfg.get("cust_ml", 0)) + int(self.filled_ml + 0.5)
            self._pour_unsaved += 1
            self._queue_ev("POUR", self.filled_ml, "%dml" % self.target_ml)
            self.beep(45)
            if self.b_tot:
                self.b_done += 1
                if self.b_done >= self.b_tot:
                    self.b_tot = 0
        else:
            self.b_tot = 0
            self._pour_unsaved += 1
            self._queue_ev("STOP", self.filled_ml, "%dml" % self.target_ml)
        self.save_stats(force=(not self.b_tot))
        self.set_view(V_DONE if completed else V_STOPPED)

    def abort_pour(self):
        if self.pour_phase:
            self.pump_stop()
            time.sleep_ms(250)
            self.finish_pour(False)

    def _auto_check(self, now, start_ms, stop_ml):
        if not self.auto_meter or self.src != METER_SENSOR:
            return
        if self.pulse_count >= AUTO_MIN_PULSES:
            self.auto_meter = False
            self.seen_flow = True
            return
        if time.ticks_diff(now, start_ms) >= AUTO_SWITCH_MS:
            self.auto_meter = False
            self.pour_armed = False
            self.src = METER_TIME
            print("meter: no flow pulses -> time mode")
            spd = self._pour_speed(self.cur_pour_spd)
            if spd != self.cur_pour_spd:
                self.cur_pour_spd = spd
                self.pump_fwd(spd)
            if stop_ml:
                self._time_plan(stop_ml, now)

    def pour_tick(self, now):
        p = self.pulse_count
        if p >= AUTO_MIN_PULSES:
            self.seen_flow = True
        if self.pour_phase == 1:
            self._auto_check(now, self.pour_start, self.target_ml)
            if self._float_low() or self._cup_missing():
                self.abort_pour()
                return
        self.filled_ml = self.run_ml()
        if self.pour_phase == 1:
            if p != self.last_pulse_snap:
                self.last_pulse_snap = p; self.last_pulse_ms = now
            # حماية الدوران الجاف: في وضع الحساس دائماً، وفي وضع الزمن إذا ثبت أن الحساس موصول وانقطع
            if self.src == METER_SENSOR or self.seen_flow:
                limit = DRY_RUN_START_MS if p == 0 else DRY_RUN_MS
                if time.ticks_diff(now, self.last_pulse_ms) > limit:
                    self.pump_stop(); self.pour_phase = 0
                    self.deduct_tank(self.filled_ml); self.save_stats(force=True)
                    self.raise_alarm("dry_run", "sensor_hint")
                    return
            if self.src == METER_TIME:
                done = self.t_fired or self.motor_en.value() == 0 or self.filled_ml >= self.target_ml
            else:
                done = p >= self.stop_pulses or self.motor_en.value() == 0
            if self.prof is not None and not done:
                pf = self.prof; el = time.ticks_diff(now, self.pour_start)
                if pf[3] <= 0:
                    if el >= pf[1] + 80:
                        self._tmr_isr(None); done = True
                elif not self.prof_t2:
                    if el >= pf[1] + 40:
                        self._prof_isr(None)
                elif time.ticks_diff(now, self.prof_t2) >= pf[3] + 80:
                    self._tmr_isr(None); done = True
            if done:
                self.pump_stop(); self.pour_phase = 2; self.settle_ms = now
                self.filled_ml = self.run_ml()
            elif self.prof is not None:
                pass
            else:
                if not self.pour_slow and self.filled_ml >= self.target_ml * (self.cfg["slow_pct"] / 100.0):
                    self.pour_slow = True
                spd = max(self.cfg["slow_min"], int(self.live_speed * self.cfg["slow_spd"] / 100)) if self.pour_slow else self.live_speed
                spd = self._pour_speed(spd)
                el = time.ticks_diff(now, self.pour_start)
                spd = self._apply_soft_spd(spd, el)
                if spd != self.cur_pour_spd:
                    self.cur_pour_spd = spd
                    self.pump_fwd(spd)
                    if self.src == METER_TIME:
                        self._time_plan(self.target_ml, now)
        elif self.pour_phase == 2:
            if time.ticks_diff(now, self.settle_ms) >= SETTLE_MS:
                self.finish_pour(True)
                return
        if time.ticks_diff(now, self.ui_last) >= 100:
            self.ui_last = now
            self.ui.pour_ui(now)

    def manual_begin(self, direction, hold_mode=False, speed=None, target_ml=0):
        self.pump_stop()
        if direction > 0 and self._float_low():
            self.raise_alarm("low_tank", "refill_hint")
            return
        self.pulse_count = 0; self.last_pulse_snap = 0; self.seen_flow = False
        self.manual_dir = direction
        self.manual_hold = hold_mode
        self.soft_ms = 0
        if speed is not None:
            self.live_speed = int(self._clamp(speed, 5, 100, self.live_speed))
            self.spd_f = float(self.live_speed)
        self.manual_target_ml = int(self._clamp(target_ml, 0, 5000, 0)) if direction > 0 else 0
        self.manual_stop_pulses = int(self.manual_target_ml * self.cfg["cal_k"] / 1000.0 + 0.5) if self.manual_target_ml else 0
        mode = METER_TIME if PIN_FLOW < 0 else self.cfg["meter"]
        self.meter_reset(METER_TIME if mode == METER_TIME else METER_SENSOR)
        self.auto_meter = (mode == METER_AUTO and direction > 0)
        self.manual_start = self.last_pulse_ms = time.ticks_ms()
        if direction > 0:
            self.cur_pour_spd = self._pour_speed(self.live_speed)
            self.pump_fwd(self.cur_pour_spd)
            if self.src == METER_TIME and self.manual_target_ml:
                self._time_plan(self.manual_target_ml, self.manual_start)
        else:
            self.pump_rev(self.live_speed)
        self.set_view(V_MANUAL)

    def cal_run(self, speed, secs, direction=1):
        self.fix_spd = int(self._clamp(speed, 5, 100, 50))
        self.run_ms = int(self._clamp(secs, 1, 55, 10) * 1000)
        self.manual_begin(1 if direction >= 0 else -1, hold_mode=False,
                          speed=self.fix_spd if direction < 0 else None)
        if self.view != V_MANUAL:
            return
        self._tmr_cancel()
        if self.stop_tmr is not None:
            self.t_armed = True
            try:
                self.stop_tmr.init(mode=Timer.ONE_SHOT, period=self.run_ms, callback=self._tmr_isr)
            except Exception as e:
                self.t_armed = False; print("tmr:", e)

    def manual_end(self, to_alarm=False):
        self.pump_stop()
        el_s = max(0, time.ticks_diff(time.ticks_ms(), self.manual_start) // 1000)
        self.cfg["pump_s"] = int(self.cfg.get("pump_s", 0)) + el_s
        if self.manual_dir > 0:
            time.sleep_ms(180)
            ml = self.run_ml()
            self._remember_run(ml)
            self.deduct_tank(ml)
            self.save_stats(force=True)
        self.manual_dir = 0
        self.manual_hold = False
        self.manual_target_ml = 0
        self.manual_stop_pulses = 0
        self.fix_spd = 0; self.run_ms = 0
        if to_alarm:
            self.raise_alarm("dry_run", "sensor_hint")
        else:
            self.set_view(V_CHOOSE)

    def manual_tick(self, now):
        if self.manual_hold and not self.b_back.is_held:
            self.manual_end()
            return
        if time.ticks_diff(now, self.manual_start) >= MANUAL_MAX_MS:
            self.manual_end()
            return
        if self.run_ms:
            if self.t_fired or time.ticks_diff(now, self.manual_start) >= self.run_ms + 300:
                self.manual_end()
                return
            if time.ticks_diff(now, self.ui_last) >= 120:
                self.ui_last = now
                self.ui.manual_ui(now)
            return
        if self.manual_dir > 0:
            if self._float_low():
                self.manual_end()
                self.raise_alarm("low_tank", "refill_hint")
                return
            self._auto_check(now, self.manual_start, self.manual_target_ml)
            p = self.pulse_count
            if p >= AUTO_MIN_PULSES:
                self.seen_flow = True
            if self.src == METER_TIME:
                if self.t_fired or (self.manual_target_ml and self.run_ml() >= self.manual_target_ml):
                    self.manual_end()
                    return
            else:
                if self.manual_stop_pulses and p >= self.manual_stop_pulses:
                    self.manual_end()
                    return
                if p != self.last_pulse_snap:
                    self.last_pulse_snap = p; self.last_pulse_ms = now
                if time.ticks_diff(now, self.last_pulse_ms) > (DRY_RUN_START_MS if p == 0 else DRY_RUN_MS):
                    self.manual_end(True)
                    return
            spd = self._pour_speed(self.live_speed)
            if spd != self.cur_pour_spd:
                self.cur_pour_spd = spd
                self.pump_fwd(spd)
                if self.src == METER_TIME and self.manual_target_ml:
                    self._time_plan(self.manual_target_ml, now)
        if time.ticks_diff(now, self.ui_last) >= 120:
            self.ui_last = now
            self.ui.manual_ui(now)

    def cip_begin(self):
        self.cip_active = True; self.cip_start = time.ticks_ms(); self.ui.ui_sec = -1
        self.cfg["cip_l"] = 0.0
        self._queue_ev("CIP_START", self.cfg["cip_min"], "%d%%" % self.cfg["cip_spd"])
        self.save_stats(force=True)
        self.pump_fwd(self.cfg["cip_spd"]); self.set_view(V_CIP)

    def cip_end(self):
        self.cip_active = False; self.pump_stop()
        el_s = max(0, time.ticks_diff(time.ticks_ms(), self.cip_start) // 1000)
        self.cfg["pump_s"] = int(self.cfg.get("pump_s", 0)) + el_s
        self.cfg["cip_l"] = 0.0
        self._queue_ev("CIP_END", el_s / 60.0, "min")
        self.save_stats(force=True)
        self.beep(40)
        self.set_view(V_CHOOSE)

    def _uis_name(self):
        """اسم وحدة الواجهة المعروضة الآن، حتى لا يُسقطها التحرير من تحتها."""
        try:
            import ui_set
            return ui_set.GROUP.get(self.view, "ui_set")
        except Exception:
            return "ui_set"

    def handle_buttons(self, now):
        for b in self.btns:
            if b.pressed:
                self.last_act_ms = now
                if self.view == V_SAVER:
                    self.beep(10)
                    self.set_view(V_CHOOSE)
                    return
                break
        if self.view >= V_PIN:
            self._uis().buttons(self, now)
            return
        if self.view == V_ALARM:
            if self.b_back.pressed or self.b_ok.pressed:
                self.lamp_alm.value(0); self.set_view(V_CHOOSE)
            return
        if self.view == V_CIP:
            if self.b_back.pressed:
                self.cip_end()
            return
        if self.view == V_MANUAL:
            if not self.manual_hold and (self.b_back.pressed or self.b_ok.pressed):
                self.manual_end()
            return
        if self.view == V_CHOOSE:
            old = self.sel_card
            if self.b_up.pressed and self.sel_card >= 3:
                self.sel_card -= 3
            elif self.b_down.pressed and self.sel_card < 3:
                self.sel_card += 3
            elif self.b_left.pressed and self.sel_card % 3 < 2:
                self.sel_card += 1
            elif self.b_right.pressed and self.sel_card % 3 > 0:
                self.sel_card -= 1
            if old != self.sel_card:
                self.beep(8)
                self.ui.draw_single_card(old); self.ui.draw_single_card(self.sel_card)
                return
            if self.b_ok.pressed:
                self.ok_armed = True
                return
            if self.ok_armed:
                if self.b_ok.is_held:
                    if time.ticks_diff(now, self.b_ok.down_ms) >= HOLD_QTY_MS:
                        self.ok_armed = False
                        self.set_view(V_QTY)
                    return
                self.ok_armed = False
                self.kp_pay = 0; self.b_tot = 0
                if self.sel_card == 5:
                    self.kp_pm = 0
                    self.kp_row = self.kp_col = 0; self.set_view(V_KEYPAD)
                else:
                    self.target_ml = self.cfg["volumes"][self.sel_card]
                    if ONE_TOUCH_START:
                        self.start_pour()
                    else:
                        self.set_view(V_CONFIRM)
                return
            if self.b_back.pressed:
                self.back_hold_armed = True
            if self.back_hold_armed:
                if self.b_back.is_held and time.ticks_diff(now, self.b_back.down_ms) >= HOLD_PUMP_MS:
                    self.back_hold_armed = False
                    if self.cfg["tank_l"] <= 0 or self._float_low():
                        self.raise_alarm("low_tank", "refill_hint")
                    else:
                        self.manual_begin(1, hold_mode=True)
                    return
                if self.b_back.released:
                    self.back_hold_armed = False
                    self.set_view(V_PIN)
                    return
            return
        if self.view == V_INFO:
            if self.b_back.pressed:
                self.set_view(V_MENU if self.role else V_CHOOSE)
            elif self.b_ok.pressed and net_web.net_mode != "ap":
                self.pending_ap = True
            return
        if self.view == V_KEYPAD:
            orow, ocol = self.kp_row, self.kp_col
            if self.b_up.pressed:
                self.kp_row = (self.kp_row - 1) % 4
            elif self.b_down.pressed:
                self.kp_row = (self.kp_row + 1) % 4
            elif self.b_left.pressed:
                self.kp_col = (self.kp_col - 1) % 3
            elif self.b_right.pressed:
                self.kp_col = (self.kp_col + 1) % 3
            if orow != self.kp_row or ocol != self.kp_col:
                self.ui.draw_kp_cell(orow, ocol); self.ui.draw_kp_cell(self.kp_row, self.kp_col)
                return
            if self.b_back.pressed:
                self.set_view(V_CHOOSE); return
            if self.b_ok.pressed:
                val = ui_screens.KP_KEYS[self.kp_row][self.kp_col]
                if val == "DEL":
                    if self.kp_str in ("", "0") and self.cfg["l_price"] > 0:
                        self.kp_pm ^= 1
                        self.set_view(V_KEYPAD)
                        return
                    self.kp_str = self.kp_str[:-1] if len(self.kp_str) > 1 else "0"
                    self.ui.draw_kp_value()
                elif val == "OK":
                    v = self.kp_ml()
                    if 50 <= v <= 5000:
                        self.kp_pay = self.kp_value() if self.kp_pm else 0
                        self.target_ml = v; self.set_view(V_CONFIRM)
                    else:
                        self.beep(60)
                        self.ui.draw_kp_err()
                        self.kp_str = "0"; self.ui.draw_kp_value()
                else:
                    if self.kp_str == "0":
                        self.kp_str = ""
                    if len(self.kp_str) < 4:
                        self.kp_str += val
                    self.ui.draw_kp_value()
            return
        if self.view == V_CONFIRM:
            if self.b_ok.pressed:
                self.start_pour()
            elif self.b_back.pressed:
                self.set_view(V_CHOOSE)
        elif self.view == V_POUR:
            if self.b_back.pressed and self.pour_phase == 1:
                self.abort_pour()
        elif self.view in (V_DONE, V_STOPPED):
            if self.b_tot and self.view == V_DONE and self.b_ok.pressed:
                self.start_pour()
            elif self.b_ok.pressed or self.b_back.pressed:
                self.b_tot = 0
                self.set_view(V_CHOOSE)

    def _cal_time(self, a, t, v):
        import cfg_util
        r = cfg_util.cal_time(self, a, t, v)
        _drop("cfg_util")
        return r

    def status_obj(self):
        now = time.ticks_ms()
        return {
            "v": FW_VERSION, "view": self.view, "state_txt": ST_NAMES[self.view] if self.view < len(ST_NAMES) else "إعدادات",
            "tank_l": round(self.cfg["tank_l"], 2), "tank_cap": self.cfg["tank_cap"],
            "bottles": self.cfg["bottles"], "revenue": self.cfg["revenue"],
            "speed": self.live_speed, "pulses": self.pulse_count,
            "pot_raw": self.pot_raw, "btns": [1 if b.is_held else 0 for b in self.btns],
            "filled_ml": round(self.filled_ml if self.view in (V_POUR, V_DONE, V_STOPPED)
                               else (self.run_ml() if self.view == V_MANUAL else 0), 1),
            "meter": self.cfg["meter"], "src": self.src, "t_ml_s": self.cfg["t_ml_s"],
            "t_dead": self.cfg["t_dead"], "rate_now": round(self.rate_ml_s(self._pour_speed(self.live_speed)), 2),
            "cal_pts": 1 if self.cfg["cal_pt"] else 0,
            "calibrated": 1 if (self.cfg["spd_tab"] or self.cfg["cal_pt"] or self.cfg["meter"] == METER_SENSOR) else 0,
            "spd_tab": self.cfg["spd_tab"], "rpm_now": self.rpm_at(self.live_speed),
            "spd_mode": self.cfg["spd_mode"], "spd_fixed": self.cfg["spd_fixed"], "pot_lock": self.cfg.get("pot_lock", 0),
            "fix_spd": self.fix_spd, "run_ms": self.run_ms, "manual_dir": self.manual_dir,
            "run_el": (time.ticks_diff(now, self.manual_start) // 100) / 10.0 if self.view == V_MANUAL else 0,
            "last_run": self.last_run and {"src": self.last_run["src"], "ml": self.last_run["ml"],
                                           "p": self.last_run["p"], "t": round(self.last_run["t"], 3),
                                           "fix": self.last_run.get("fix", 0),
                                           "avg_spd": round(self.last_run["a"] / self.last_run["t"], 1) if self.last_run["t"] > 0 else 0},
            "target_ml": self.target_ml, "cip": self.cip_active,
            "cip_s": time.ticks_diff(now, self.cip_start) // 1000 if self.cip_active else 0,
            "cip_due": 1 if self.cip_due() else 0, "cip_l": self.cfg.get("cip_l", 0.0),
            "pump_h": round(self.cfg.get("pump_s", 0) / 3600.0, 2),
            "manual": self.manual_dir, "manual_target_ml": self.manual_target_ml,
            "alarm": self.alarm_key if self.view == V_ALARM else "",
            "alarm_code": self.alarm_code if self.view == V_ALARM else "",
            "cups": self.cfg["cups"], "role": self.role, "day_in": self.cfg["day_in"],
            "volumes": self.cfg["volumes"], "prices": self.cfg["prices"], "cur_key": self.cfg["cur_key"],
            "cal_k": self.cfg["cal_k"], "slow_pct": self.cfg["slow_pct"],
            "comp_ml": self.cfg["comp_ml"], "theme": self.cfg["theme"],
            "default_pin": 1 if self.cfg["admin_pin"] == "4826" else 0,
            "open_ap": 0 if self.cfg.get("ap_pass") else 1,
            "wdt_on": self.cfg.get("wdt_on", 1),
            "net_mode": "sta" if net_web.wifi_connected() else net_web.net_mode,
            "wifi_ssid": self.cfg["wifi_ssid"], "ip": net_web.get_ip_str(),
            "host": net_web.HOSTNAME + ".local", "port": net_web.srv_port, "ap_ssid": self.cfg.get("ap_ssid", net_web.AP_SSID),
            "net_error": net_web.get_net_error(), "rssi": net_web.get_rssi(),
            "uptime_s": time.ticks_diff(now, self.boot_ms) // 1000, "mem": gc.mem_free(),
        }

    def handle_api(self, cl, method, path, data, send_json, wifi_scan_json):
        if path.startswith("/api/adm/"):
            if self.view == V_POUR:
                send_json(cl, {"error": "busy", "msg": fault_codes.m("E-23")}, 409); return
            if self._ui_set is not None:
                send_json(cl, {"error": "busy", "msg": fault_codes.m("E-24")}, 409); return
            sub = path[9:]
            if sub in ("cal_run", "cal_point", "cal_del", "rate", "time",
                       "report", "csv", "shift_close", "cfg_export", "cfg_import"):
                mod_name = "admin_ext"
            elif sub.startswith(("label_", "file_")):
                mod_name = "admin_ota"
            else:
                mod_name = "admin_api"
            import sys
            gc.collect()
            try:
                m = __import__(mod_name)
                m.handle(self, cl, method, sub, data, send_json)
            finally:
                sys.modules.pop(mod_name, None)
                gc.collect()
            return
        if path == "/api/status":
            send_json(cl, self.status_obj()); return
        if path == "/api/wifi_scan":
            wifi_scan_json(cl); return
        import sys
        gc.collect()
        try:
            import api_ops
            api_ops.handle(self, cl, method, path, data, send_json)
        finally:
            sys.modules.pop("api_ops", None)
            gc.collect()

    def reconnect_with_ui(self, to_ap=False, auto=False):
        self.pump_stop()
        if self._ui_set is not None:
            self.role = 0
            self.uis_free()
        self.ui.draw_connecting()
        self._apply_net_cfg()
        if to_ap:
            net_web.start_setup_ap(self.feed, scan=False)
        else:
            net_web.connect_wifi(self.cfg, self.feed)
        self.set_view(V_CHOOSE if auto else V_INFO)

    def hard_reset(self):
        print("USER RESET (OK+BACK)")
        try:
            self.pump_stop()
        except Exception:
            pass
        try:
            self.lamp_run.value(0)
            self.lamp_alm.value(0)
        except Exception:
            pass
        try:
            self.beep(60)
        except Exception:
            pass
        try:
            self.save_stats(force=True)
        except Exception:
            pass
        try:
            self.tft.rst.value(0)
        except Exception:
            pass
        time.sleep_ms(80)
        import machine
        machine.reset()

    def _check_reset_combo(self, now):
        if self.b_ok.is_held and self.b_back.is_held:
            self.ok_armed = False
            self.back_hold_armed = False
            self.b_ok.pressed = False; self.b_ok.released = False
            self.b_back.pressed = False; self.b_back.released = False
            self._rst_wait_rel = True
            if self._rst_combo_ms == 0:
                self._rst_combo_ms = now
                if self.pour_phase or self.manual_dir or self.cip_active:
                    self.pump_stop()
            elif time.ticks_diff(now, self._rst_combo_ms) >= 500:
                self.hard_reset()
            return True
        self._rst_combo_ms = 0
        if self._rst_wait_rel:
            self.ok_armed = False
            self.back_hold_armed = False
            self.b_ok.pressed = False; self.b_ok.released = False
            self.b_back.pressed = False; self.b_back.released = False
            if not self.b_ok.is_held and not self.b_back.is_held:
                self._rst_wait_rel = False
            return True
        return False

    def boot(self):
        self.boot_ms = time.ticks_ms()
        self.last_act_ms = self.boot_ms
        self.pump_stop()
        self.ui.draw_splash(0, self)
        self.live_speed = self.read_speed(); self.spd_f = float(self.live_speed)
        self.ui.draw_splash(0.3, self)
        self._apply_net_cfg()
        if str(self.cfg.get("wifi_ssid", "")).strip():
            net_web.connect_wifi(self.cfg, self.feed)
        elif not (net_web.net_mode == "ap" and net_web.ap is not None and net_web.ap.active()
                  and net_web.ap.config("essid") == self.cfg.get("ap_ssid") and not self.cfg.get("ap_pass")):
            net_web.start_setup_ap(self.feed, scan=False)
        self.ui.draw_splash(0.75, self)
        net_web.start_server()
        self.ui.draw_splash(1.0, self)
        self._queue_ev("BOOT", self.cfg["tank_l"], "v" + FW_VERSION)
        self.beep(35)
        time.sleep_ms(160)
        self.set_view(V_CHOOSE)

    def run(self):
        last_adc = 0
        last_http_try = 0
        last_mem_chk = 0
        upd_open = True
        while True:
            try:
                now = time.ticks_ms()
                self.feed()
                if self.buz_off_ms and time.ticks_diff(now, self.buz_off_ms) >= 0:
                    self.buz_off_ms = 0
                    if self.buz_pin is not None:
                        self.buz_pin.value(0)
                if not self.wdt_armed and USE_WDT and self.cfg.get("wdt_on", 1) and time.ticks_diff(now, self.boot_ms) >= WDT_GRACE_MS:
                    self.wdt_armed = True
                    try:
                        from machine import WDT
                        self.wdt = WDT(timeout=20000)
                        print("WDT armed 20s")
                    except Exception as e:
                        print("WDT:", e)
                if net_web.srv is None and time.ticks_diff(now, last_http_try) >= 10000:
                    last_http_try = now
                    net_web.start_server()
                if time.ticks_diff(now, last_adc) >= 40:
                    last_adc = now
                    self.spd_f = self.spd_f * 0.35 + self.read_speed() * 0.65
                    sp = int(self.spd_f + 0.5)
                    if self.cfg["spd_mode"] == 1:
                        sp = self.cfg["spd_fixed"]
                    if abs(sp - self.live_speed) >= 1 or (sp != self.live_speed and sp in (20, 100)):
                        self.live_speed = sp
                    if self.view != V_SAVER:
                        self.ui.draw_speed_badge()

                for b in self.btns:
                    b.update(now)
                if not self._check_reset_combo(now):
                    self.handle_buttons(now)
                net_web.handle_http(self)

                if self.view == V_POUR:
                    self.pour_tick(now)
                elif self.view == V_MANUAL:
                    self.manual_tick(now)
                elif self.view == V_CIP:
                    if time.ticks_diff(now, self.cip_start) >= self.cfg["cip_min"] * 60000:
                        self.cip_end()
                    else:
                        self.ui.cip_ui(now)
                elif self.view == V_ALARM:
                    if time.ticks_diff(now, self.alarm_blink) >= 500:
                        self.alarm_blink = now
                        self.lamp_alm.value(0 if self.lamp_alm.value() else 1)
                elif self.view == V_DONE:
                    lim = max(1, self.b_gap) if self.b_tot else DONE_SHOW_MS
                    self.ui.result_countdown(now, lim)
                    if time.ticks_diff(now, self.view_ms) >= lim:
                        if self.b_tot:
                            self.start_pour()
                        else:
                            self.set_view(V_CHOOSE)
                elif self.view == V_STOPPED:
                    self.ui.result_countdown(now, STOP_SHOW_MS)
                    if time.ticks_diff(now, self.view_ms) >= STOP_SHOW_MS:
                        self.set_view(V_CHOOSE)
                elif self.view == V_INFO:
                    if time.ticks_diff(now, self.view_ms) >= INFO_IDLE_MS:
                        self.set_view(V_CHOOSE)
                elif self.view == V_CHOOSE:
                    sv = self.cfg.get("saver_s", 120)
                    if sv > 0 and time.ticks_diff(now, self.last_act_ms) >= sv * 1000:
                        self.set_view(V_SAVER)
                elif self.view >= V_PIN and self.view != V_SAVER:
                    self._uis().tick(self, now)

                if self.stats_dirty and self.view in IDLE_VIEWS and time.ticks_diff(now, self.stats_dirty_ms) >= 12000:
                    self.save_stats(force=True)

                if upd_open and time.ticks_diff(now, self.boot_ms) >= 45000:
                    upd_open = False
                    try:
                        os.remove("upd.txt")
                    except OSError:
                        pass
                if (self.view in IDLE_VIEWS and time.ticks_diff(now, last_mem_chk) >= 5000
                        and time.ticks_diff(now, net_web.last_req_ms) >= 30000):
                    last_mem_chk = now
                    try:
                        import esp32
                        free = 0
                        for x in esp32.idf_heap_info(esp32.HEAP_DATA):
                            free += x[1]
                        if free < WIFI_MEM_MIN:
                            # قبل إعادة التشغيل: حاوِل التحرير. الحارس كان
                            # يُعيد تشغيل الماكينة كاملة لأن ذاكرة النظام
                            # انخفضت، بلا محاولة واحدة لاسترجاعها — فينقطع
                            # الموقع تحت يد المستخدم بلا داعٍ في أغلب الحالات.
                            before = free
                            for _m in ("ui_set", "ui_menu", "ui_a", "ui_b", "ui_c",
                                       "ui_d", "ui_dcfg", "ui_e", "ui_f", "ui_m",
                                       "ui_w", "ui_idle", "admin_ext", "admin_ota",
                                       "api_ops"):
                                if _m != self._uis_name():
                                    _drop(_m)
                            try:
                                net_web.drop_idle_sessions()
                            except Exception:
                                pass
                            gc.collect()
                            free = 0
                            for x in esp32.idf_heap_info(esp32.HEAP_DATA):
                                free += x[1]
                            print("mem recover %d -> %d" % (before, free))
                        if free < WIFI_MEM_MIN:
                            # تشخيص قبل إعادة التشغيل: الرقم وحده لا يقول من أكل
                            # الذاكرة. المناطق وعدد عملاء AP يحدّدان السبب في
                            # المرة القادمة بلا تخمين.
                            print("low system memory", free, "-> clean restart")
                            try:
                                print("  view", self.view, "py free", gc.mem_free())
                                print("  heap regions (total,free,largest,min):",
                                      esp32.idf_heap_info(esp32.HEAP_DATA))
                                print("  ap clients:", net_web.ap_clients(),
                                      "mode", net_web.net_mode)
                            except Exception as _de:
                                print("  diag:", _de)
                            self.save_stats(force=True)
                            self.pending_reboot = now
                    except Exception:
                        pass
                if self.pending_reboot and time.ticks_diff(now, self.pending_reboot) >= 0:
                    self.pump_stop()
                    self.save_stats(force=True)
                    import machine
                    machine.reset()
                if self.pending_redraw:
                    if self.view in IDLE_VIEWS:
                        self.pending_redraw = False
                        self.ui.hdr_dirty = True
                        self.set_view(V_CHOOSE if self.view == V_SAVER else self.view)
                    elif self.view >= V_PIN:
                        # المشغّل داخل شاشة إعدادات على الجهاز. تغيير اللغة من
                        # الموقع لا يظهر إلا هنا أصلًا (lang يحكم شاشات
                        # الإعدادات وحدها)، فإعادة الرسم لها لا للشاشة الخاملة.
                        self.pending_redraw = False
                        try:
                            self._uis().draw(self, self.view)
                        except Exception as _re:
                            print("redraw set view:", _re)
                if self.view in IDLE_VIEWS:
                    if self.pending_wifi_reconnect:
                        self.pending_wifi_reconnect = False
                        self.reconnect_with_ui(False)
                    elif self.pending_ap:
                        self.pending_ap = False
                        self.reconnect_with_ui(True)
                    else:
                        net_web.wifi_tick(now, self)

                if time.ticks_diff(now, self.ui_last) >= 1000 and self.view not in (V_POUR, V_MANUAL):
                    self.ui_last = now
                    if self.view == V_SAVER:
                        self.ui.saver_ui(now)
                    else:
                        self.ui.draw_tank_badge()
                        self.ui.draw_wifi_icon()
                time.sleep_ms(3)
            except KeyboardInterrupt:
                self.pump_stop()
                raise
            except Exception as e:
                print("Loop error:", e)
                self.pump_stop()
                if self.b_ok.pin.value() == 0 and self.b_back.pin.value() == 0:
                    self.hard_reset()
                try:
                    self.set_view(V_CHOOSE)
                except Exception:
                    pass
                time.sleep_ms(200)


_app = None
def boot(spi=None):
    global _app
    gc.collect()
    try:
        net_web.start_setup_ap(lambda: None, scan=True)
    except Exception as e:
        print("early AP:", e)
    gc.collect()
    _app = SmartMilkApp(spi)
    _app.boot()

def run():
    _app.run()
