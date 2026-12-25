import gc
import time
import math
import struct
from machine import Pin

ASSET_FILE = "assets.bin"
FILL_BUF = 4608          # بايت لكل كتابة SPI (كان 1536): كتابات أقل = رسم أسرع
ROW_BUF  = 4608

# توسيع صورة 1-بت إلى ألوان RGB بكود آلي (viper) بدل حلقة بايثون: أسرع ~20 مرة.
# يكتب عدة صفوف متتالية في المخزن ليرسلها دفعة واحدة.
try:
    import micropython

    @micropython.viper
    def _bm_expand(src, so: int, dst, lut, rb: int, nrows: int, nb: int) -> int:
        s = ptr8(src); d = ptr8(dst); L = ptr8(lut)
        i = so; p = 0; r = 0
        while r < nrows:
            q = p; k = 0
            while k < rb:
                v = s[i]; i += 1
                a = (v >> 4) * 12; b = (v & 15) * 12
                j = 0
                while j < 12:
                    d[q + j] = L[a + j]
                    d[q + 12 + j] = L[b + j]
                    j += 1
                q += 24; k += 1
            p += nb; r += 1
        return p

    @micropython.viper
    def _px_fill(dst, off: int, n: int, c: int):
        d = ptr8(dst)
        c0 = (c >> 16) & 255; c1 = (c >> 8) & 255; c2 = c & 255
        p = off; e = off + n * 3
        while p < e:
            d[p] = c0; d[p + 1] = c1; d[p + 2] = c2
            p += 3
    _FAST = True
except Exception as _e:
    print("viper off:", _e)
    _FAST = False
class _BMIdx:
    def __init__(self):
        self.fast = {}
        self.ov = {}
        self.idx = b""
        self.n = 0

    def _scan(self, key):
        b = self.idx
        if not b or not key:
            return None
        kb = key.encode()
        kl0 = len(kb)
        p = 0
        lim = len(b)
        while p < lim:
            kl = b[p]; p += 1
            if p + kl + 8 > lim:
                break
            if kl == kl0 and b[p:p + kl] == kb:
                return struct.unpack("<HHI", b[p + kl:p + kl + 8])
            p += kl + 8
        return None

    def get(self, key, default=None):
        v = self.ov.get(key)
        if v is not None:
            return v
        v = self.fast.get(key)
        if v is not None:
            return v
        v = self._scan(key)
        return v if v is not None else default

    def __getitem__(self, key):
        v = self.get(key)
        if v is None:
            raise KeyError(key)
        return v

    def __setitem__(self, key, val):
        if len(key) == 2 and key[0] in "sml":
            self.fast[key] = val
        else:
            self.ov[key] = val

    def __contains__(self, key):
        return (key in self.ov) or (key in self.fast) or (self._scan(key) is not None)

    def __iter__(self):
        seen = set()
        for k in self.fast:
            seen.add(k); yield k
        for k in self.ov:
            if k not in seen:
                seen.add(k); yield k
        b = self.idx; p = 0; lim = len(b)
        while p < lim:
            kl = b[p]; p += 1
            if p + kl + 8 > lim:
                break
            k = b[p:p + kl].decode()
            p += kl + 8
            if k not in seen:
                yield k

    def pop(self, key, default=None):
        return self.ov.pop(key, default)

    def clear(self):
        self.fast.clear(); self.ov.clear(); self.idx = b""; self.n = 0

    def __len__(self):
        return self.n + len(self.ov) + len(self.fast)


BM = _BMIdx()
ORIG = {}      # النصوص الأصلية للنصوص المعدّلة من الموقع (للرجوع إليها)
DASH_OFF = 0
DASH_LEN = 0
DASH_ETAG = '"sm"'
_af = None

def _u16(b, i): return b[i] | (b[i + 1] << 8)
def _u32(b, i): return b[i] | (b[i + 1] << 8) | (b[i + 2] << 16) | (b[i + 3] << 24)

def load_assets():
    global _af, DASH_OFF, DASH_LEN, DASH_ETAG
    BM.clear()
    f = open(ASSET_FILE, "rb")
    hdr = f.read(6)
    if hdr[:4] != b"SMA1":
        raise ValueError("Invalid assets.bin")
    n = _u16(hdr, 4)
    etag = None
    digits = []
    parts = bytearray()
    cnt = 0
    for _ in range(n):
        kl = f.read(1)[0]
        kb = f.read(kl)
        key = kb.decode()
        m = f.read(12)
        w, h, off, ln = _u16(m, 0), _u16(m, 2), _u32(m, 4), _u32(m, 8)
        if key == "__dash__":
            DASH_OFF, DASH_LEN = off, ln
        elif key == "__etag__":
            etag = (off, ln)
        elif kl == 2 and key[0] in "sml":
            digits.append((key, w, h, off))
        else:
            parts.append(kl)
            parts.extend(kb)
            parts.extend(struct.pack("<HHI", w, h, off))
            cnt += 1
    BM.idx = bytes(parts)
    BM.n = cnt
    parts = None
    if etag:
        f.seek(etag[0])
        DASH_ETAG = f.read(etag[1]).decode()
    for key, w, h, off in digits:
        f.seek(off)
        BM.fast[key] = (w, h, f.read(((w + 7) // 8) * h))
    digits = None
    _af = f
    load_labels()
    gc.collect()

def load_labels():
    import os
    for n in os.listdir():
        if n.startswith("lb_") and n.endswith(".bin"):
            try:
                with open(n, "rb") as lf:
                    hd = lf.read(4)
                w, h = _u16(hd, 0), _u16(hd, 2)
                if 1 <= w <= 470 and 1 <= h <= 160 and ((w + 7) // 8) * h <= 1536:
                    k = n[3:-4]
                    base = BM._scan(k)
                    if base is not None and k not in ORIG:
                        ORIG[k] = base
                    BM.ov[k] = (w, h, n)
            except Exception as e:
                print("label", n, e)

def rgb(r, g, b):
    return bytes((r & 0xFC, g & 0xFC, b & 0xFC))

LINE_H = {"s": 14, "m": 22, "l": 29}
COLON_W = {"s": 7, "m": 10, "l": 13}

# تسلسل تهيئة ILI9488 الكامل من ورقة البيانات. الاكتفاء بـ SWRESET و SLPOUT
# وحدهما يترك مسجلات الطاقة والقاما و VCOM على قيم المصنع، وبعض الوحدات
# تبقى معه سوداء أو مزرقة رغم وصول كل الأوامر سليمة.
# PIXFMT و MADCTL تُرسلان بعد الجدول لأنهما تتبعان الدوران، ثم SLPOUT ثم DISPON.
_INIT_FULL = (
    (0xE0, bytes.fromhex('00030908160A3F784C090A08161A0F')),    # قاما موجب
    (0xE1, bytes.fromhex('001619030F05324546040E0D35370F')),    # قاما سالب
    (0xC0, bytes.fromhex('1715')),                              # تحكم الطاقة 1
    (0xC1, bytes.fromhex('41')),                                # تحكم الطاقة 2
    (0xC5, bytes.fromhex('001280')),                            # VCOM
    (0xB0, bytes.fromhex('00')),                                # وضع الواجهة
    (0xB1, bytes.fromhex('A0')),                                # تردد الإطار
    (0xB4, bytes.fromhex('02')),                                # تحكم القلب
    (0xB6, bytes.fromhex('02023B')),                            # تحكم العرض
    (0xB7, bytes.fromhex('C6')),                                # ETMOD
    (0xF7, bytes.fromhex('A9512C82')),                          # ضبط داخلي
)


class ILI9488:
    def __init__(self, spi, cs, dc, rst, width=480, height=320, rotation=1, baudrate=20000000):
        gc.collect()
        self.spi = spi
        self.cs = cs; self.dc = dc; self.rst = rst
        self.width = width; self.height = height
        self._rotation = rotation
        self._baud = baudrate
        self.cs.init(Pin.OUT, value=1)
        self.dc.init(Pin.OUT, value=0)
        self.rst.init(Pin.OUT, value=0)
        # مخزن واحد مشترك للتعبئة والنصوص والصفوف (يوفر 4.6KB من الذاكرة)
        self._buf = bytearray(FILL_BUF + 24)
        self._mv = memoryview(self._buf)
        self._buf_col = None
        self._row = self._buf
        self._bm = bytearray(1536)
        self._bmv = memoryview(self._bm)
        self._rmv = self._mv
        self._win = bytearray(4)
        self._luts = {}
        self._corners = {}
        self.hw_init(rotation)

    def hw_init(self, rotation=None):
        if rotation is not None:
            self._rotation = rotation
        self.cs.value(1)
        self.dc.value(0)
        if hasattr(self.spi, "init"):
            try:
                self.spi.init(baudrate=4000000)
            except Exception:
                pass
        self.rst.value(1); time.sleep_ms(30)
        self.rst.value(0); time.sleep_ms(80)
        self.rst.value(1); time.sleep_ms(150)
        self._cmd(0x01); time.sleep_ms(150)
        for c, d in _INIT_FULL:
            self._cmd(c, d)
            time.sleep_ms(5)
        self._cmd(0x3A, b'\x66')
        self._cmd(0x36, b'\x28' if self._rotation == 1 else b'\xE8')
        self._cmd(0x20)
        self._cmd(0x13)
        self._cmd(0x11); time.sleep_ms(150)
        self._cmd(0x29); time.sleep_ms(60)
        if hasattr(self.spi, "init"):
            try:
                self.spi.init(baudrate=self._baud)
            except Exception:
                pass

    def _cmd(self, c, data=None):
        self.cs.value(0); self.dc.value(0)
        self.spi.write(bytes((c,)))
        if data is not None:
            self.dc.value(1); self.spi.write(data)
        self.cs.value(1)

    def _set_win(self, x0, y0, x1, y1):
        b = self._win
        self.cs.value(0)
        self.dc.value(0); self.spi.write(b'\x2A')
        b[0] = x0 >> 8; b[1] = x0 & 0xFF; b[2] = x1 >> 8; b[3] = x1 & 0xFF
        self.dc.value(1); self.spi.write(b)
        self.dc.value(0); self.spi.write(b'\x2B')
        b[0] = y0 >> 8; b[1] = y0 & 0xFF; b[2] = y1 >> 8; b[3] = y1 & 0xFF
        self.dc.value(1); self.spi.write(b)
        self.dc.value(0); self.spi.write(b'\x2C')
        self.dc.value(1)

    def _pattern(self, color):
        if color == self._buf_col:
            return
        mv = self._mv
        mv[0] = color[0]; mv[1] = color[1]; mv[2] = color[2]
        n = 3; total = len(self._buf)
        while n < total:
            m = min(n, total - n)
            mv[n:n + m] = mv[0:m]
            n += m
        self._buf_col = color

    def fill_rect(self, x, y, w, h, color):
        x = int(x); y = int(y); w = int(w); h = int(h)
        if x < 0: w += x; x = 0
        if y < 0: h += y; y = 0
        if x + w > self.width: w = self.width - x
        if y + h > self.height: h = self.height - y
        if w <= 0 or h <= 0:
            return
        self._pattern(color)
        self._set_win(x, y, x + w - 1, y + h - 1)
        total = w * h * 3
        mv = self._mv; n = len(self._buf)
        while total > n:
            self.spi.write(mv); total -= n
        self.spi.write(mv[:total])
        self.cs.value(1)

    def fill(self, color):
        self.fill_rect(0, 0, self.width, self.height, color)

    def hline(self, x, y, w, color):
        self.fill_rect(x, y, w, 1, color)

    def _corner(self, r):
        c = self._corners.get(r)
        if c is None:
            c = []
            for i in range(r):
                yy = r - i - 0.5
                c.append(r - int(math.sqrt(max(0.0, r * r - yy * yy)) + 0.5))
            self._corners[r] = c
        return c

    def rr_rows(self, x, y, w, h, r, r0, r1, color):
        r = min(r, w // 2, h // 2)
        r0 = max(0, r0); r1 = min(h, r1)
        if r1 <= r0:
            return
        ins = self._corner(r) if r > 1 else None
        i = r0
        while i < r1:
            if ins is not None and i < r:
                d = ins[i]
            elif ins is not None and i >= h - r:
                d = ins[h - 1 - i]
            else:
                end = min(r1, h - r) if ins is not None else r1
                self.fill_rect(x, y + i, w, end - i, color)
                i = end
                continue
            j = i + 1
            while j < r1 and ((j < r and ins[j] == d) or (j >= h - r and ins[h - 1 - j] == d)):
                j += 1
            self.fill_rect(x + d, y + i, w - 2 * d, j - i, color)
            i = j

    def fill_round_rect(self, x, y, w, h, r, color, outer=None):
        if outer is not None:
            rr = min(r, w // 2, h // 2)
            if self._scan(x, y, w, h, ((0, 0, w, h, rr, color, self._corner(rr) if rr > 1 else None),), outer):
                return
        self.rr_rows(x, y, w, h, r, 0, h, color)

    # ---------- رسم سريع بنافذة واحدة ----------
    # كل شكل مستدير كان يُرسم شرائح كثيرة، وكل شريحة تكلف ~1.3ms لضبط النافذة.
    # هنا نضبط النافذة مرة واحدة ونحسب لون كل بكسل في الذاكرة، بما فيه لون
    # الخلفية حول الزوايا (outer)، ثم نرسل عدة صفوف في كتابة واحدة.
    def _run(self, off, n, c):
        if n <= 0:
            return
        self._buf_col = None
        if _FAST:
            _px_fill(self._row, off, n, (c[0] << 16) | (c[1] << 8) | c[2])
            return
        mv = self._rmv
        mv[off] = c[0]; mv[off + 1] = c[1]; mv[off + 2] = c[2]
        done = 3; total = n * 3
        while done < total:
            m = min(done, total - done)
            mv[off + done:off + done + m] = mv[off:off + m]
            done += m

    def _scan(self, x, y, W, H, layers, outer):
        # layers: (ox, oy, w, h, r, color, insets) تُرسم بالترتيب فوق outer
        if x < 0 or y < 0 or x + W > self.width or y + H > self.height or W <= 0 or H <= 0:
            return False
        nb = W * 3
        per = ROW_BUF // nb
        if per < 1:
            return False
        mv = self._rmv
        # الصفوف التي يتغير فيها الشكل فقط (بداية/نهاية طبقة وصفوف الزوايا)؛
        # بقية الصفوف نسخة من الصف السابق، فلا نحسبها في بايثون.
        dirty = bytearray(H + 1)
        dirty[0] = 1
        for L in layers:
            oy = L[1]; lh = L[3]; r = L[4] if L[6] is not None else 0
            for i in range(max(0, oy), min(H, oy + r + 1)):
                dirty[i] = 1
            for i in range(max(0, oy + lh - r), min(H, oy + lh + 1)):
                dirty[i] = 1
        self._set_win(x, y, x + W - 1, y + H - 1)
        k = 0; prev = None; poff = 0
        for yy in range(H):
            off = k * nb
            if prev is not None and not dirty[yy]:
                mv[off:off + nb] = mv[poff:poff + nb]
                poff = off
                k += 1
                if k == per:
                    self.spi.write(mv[:k * nb]); k = 0
                continue
            key = []
            for L in layers:
                i = yy - L[1]
                if 0 <= i < L[3]:
                    d = 0; ins = L[6]
                    if ins is not None:
                        r = L[4]
                        if i < r:
                            d = ins[i]
                        elif i >= L[3] - r:
                            d = ins[L[3] - 1 - i]
                    key.append(L[0] + d); key.append(L[0] + L[2] - d)
                else:
                    key.append(-1); key.append(-1)
            off = k * nb
            if key == prev:
                mv[off:off + nb] = mv[poff:poff + nb]
            else:
                self._run(off, W, outer)
                j = 0
                for L in layers:
                    a = key[j]; b = key[j + 1]; j += 2
                    if a >= 0 and b > a:
                        self._run(off + a * 3, b - a, L[5])
                prev = key
            poff = off
            k += 1
            if k == per:
                self.spi.write(mv[:k * nb]); k = 0
        if k:
            self.spi.write(mv[:k * nb])
        self.cs.value(1)
        return True

    def hdots(self, x, y, w, on, off, color, bg):
        # خط منقط في كتابة واحدة بدل مستطيل لكل نقطة
        if w * 3 > ROW_BUF:
            return
        self._run(0, w, bg)
        p = 0
        while p < w:
            self._run(p * 3, min(on, w - p), color)
            p += on + off
        self._set_win(x, y, x + w - 1, y)
        self.spi.write(self._rmv[:w * 3])
        self.cs.value(1)

    def card(self, x, y, w, h, r, bg, border, shadow=None, bw=2, outer=None):
        if outer is not None:
            R = min(r, w // 2, h // 2)
            iw = w - 2 * bw; ih = h - 2 * bw
            Ri = min(max(1, r - bw), iw // 2, ih // 2)
            lay = []
            if shadow is not None:
                lay.append((2, 3, w, h, R, shadow, self._corner(R) if R > 1 else None))
            lay.append((0, 0, w, h, R, border, self._corner(R) if R > 1 else None))
            lay.append((bw, bw, iw, ih, Ri, bg, self._corner(Ri) if Ri > 1 else None))
            sw = 2 if shadow is not None else 0
            sh = 3 if shadow is not None else 0
            if self._scan(x, y, w + sw, h + sh, lay, outer):
                return
        # نفس الشكل السابق تماماً، لكن كل بكسل يُرسم مرة واحدة تقريباً بدل 3 مرات
        # (الظل ثم الإطار ثم الخلفية كانت تغطي بعضها بالكامل).
        R = min(r, w // 2, h // 2)
        if shadow is not None:
            sx = x + 2; sy = y + 3
            self.rr_rows(sx, sy, w, h, r, 0, R, shadow)
            if h - 2 * R > 0:
                self.fill_rect(x + w, sy + R, 2, h - 2 * R, shadow)
            self.rr_rows(sx, sy, w, h, r, max(0, h - R - 3), h, shadow)
        T = max(R, bw)
        self.rr_rows(x, y, w, h, r, 0, T, border)
        self.rr_rows(x, y, w, h, r, max(T, h - T), h, border)
        if h - 2 * T > 0:
            self.fill_rect(x, y + T, bw, h - 2 * T, border)
            self.fill_rect(x + w - bw, y + T, bw, h - 2 * T, border)
        self.fill_round_rect(x + bw, y + bw, w - 2 * bw, h - 2 * bw, max(1, r - bw), bg)

    def fill_circle(self, cx, cy, r, color, outer=None):
        if outer is not None:
            n = 2 * r + 1
            ins = [r - int(math.sqrt(r * r - (i - r) * (i - r)) + 0.5) for i in range(n)]
            if self._scan(cx - r, cy - r, n, n, ((0, 0, n, n, n, color, ins),), outer):
                return
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(r * r - dy * dy) + 0.5)
            self.fill_rect(cx - dx, cy + dy, 2 * dx + 1, 1, color)

    def _lut(self, fg, bg):
        key = fg + bg
        lut = self._luts.get(key)
        if lut is None:
            if len(self._luts) > 10:
                self._luts = {}
            lut = bytearray(16 * 12)
            for n in range(16):
                for b in range(4):
                    c = fg if n & (8 >> b) else bg
                    o = n * 12 + b * 3
                    lut[o] = c[0]; lut[o + 1] = c[1]; lut[o + 2] = c[2]
            self._luts[key] = lut
        return lut

    def draw_bm(self, key, x, y, fg, bg, align="C"):
        bmp = BM.get(key)
        if bmp is None:
            return 0
        w, h, data = bmp
        if align == "C":
            x = int(x - w // 2)
        elif align == "R":
            x = int(x - w)
        rb = (w + 7) // 8
        if isinstance(data, int):
            nbytes = rb * h
            _af.seek(data)
            _af.readinto(self._bmv[:nbytes])
            data = self._bm
        elif isinstance(data, str):
            nbytes = rb * h
            try:
                with open(data, "rb") as lf:
                    lf.seek(4)
                    lf.readinto(self._bmv[:nbytes])
            except Exception:
                return 0
            data = self._bm
        return self._blit(data, w, h, x, y, fg, bg)

    def blit_file(self, f, off, w, h, x, y, fg, bg, align="C"):
        if w <= 0 or h <= 0 or w > self.width or h > self.height:
            return 0
        nbytes = ((w + 7) // 8) * h
        if nbytes > len(self._bm):
            return 0
        if align == "C":
            x = int(x - w // 2)
        elif align == "R":
            x = int(x - w)
        f.seek(off)
        f.readinto(self._bmv[:nbytes])
        return self._blit(self._bm, w, h, x, y, fg, bg)

    def txt(self, s, x, y, fg, bg, sc=2, align="L"):
        # نص لاتيني بالخط المدمج في MicroPython (8×8) مكبّر sc مرات.
        # لا يحتاج أي ملف خطوط.
        import framebuf
        n = len(s)
        w = n * 8 * sc; h = 8 * sc; rb = (w + 7) // 8
        if not n or rb * h > len(self._bm):
            return 0
        src = bytearray(n * 8)
        framebuf.FrameBuffer(src, n * 8, 8, framebuf.MONO_HLSB).text(s, 0, 0, 1)
        d = self._bm; mv = self._bmv
        for r in range(8):
            o = r * sc * rb
            for k in range(rb):
                d[o + k] = 0
            so = r * n
            for px in range(n * 8):
                if src[so + (px >> 3)] & (0x80 >> (px & 7)):
                    q = px * sc
                    for j in range(sc):
                        d[o + ((q + j) >> 3)] |= 0x80 >> ((q + j) & 7)
            for j in range(1, sc):
                mv[o + j * rb:o + (j + 1) * rb] = mv[o:o + rb]
        if align == "C":
            x -= w // 2
        elif align == "R":
            x -= w
        return self._blit(d, w, h, x, y, fg, bg)

    def _blit(self, data, w, h, x, y, fg, bg):
        if w <= 0 or h <= 0 or w > self.width or h > self.height:
            return 0
        x = max(0, min(self.width - w, int(x)))
        y = max(0, min(self.height - h, int(y)))
        rb = (w + 7) // 8
        lut = self._lut(fg, bg)
        mv = self._rmv
        self._buf_col = None
        nb = w * 3
        self._set_win(x, y, x + w - 1, y + h - 1)
        if _FAST:
            per = max(1, ROW_BUF // nb)
            row = 0; so = 0
            while row < h:
                n = min(per, h - row)
                tot = _bm_expand(data, so, self._row, lut, rb, n, nb)
                self.spi.write(mv[:tot])
                so += n * rb; row += n
            self.cs.value(1)
            return w
        lut = memoryview(lut)
        i = 0
        for _ in range(h):
            p = 0
            for _ in range(rb):
                v = data[i]; i += 1
                a = (v >> 4) * 12; b = (v & 15) * 12
                mv[p:p + 12] = lut[a:a + 12]
                mv[p + 12:p + 24] = lut[b:b + 12]
                p += 24
            self.spi.write(mv[:nb])
        self.cs.value(1)
        return w

    def bm_w(self, key):
        b = BM.get(key)
        return b[0] if b else 0

    def num_width(self, s, size="m"):
        gap = 1 if size == "s" else 2
        tw = 0
        for ch in s:
            if ch == " ":
                tw += 6
            elif ch == ":":
                tw += COLON_W[size] + gap
            elif (size + ch) in BM:
                tw += BM[size + ch][0] + gap
        return tw

    def draw_num(self, s, x, y, fg, bg, size="m", align="C"):
        s = str(s)
        gap = 1 if size == "s" else 2
        lh = LINE_H[size]
        tw = self.num_width(s, size)
        if align == "C":
            cx = int(x - tw // 2)
        elif align == "R":
            cx = int(x - tw)
        else:
            cx = int(x)
        for ch in s:
            if ch == " ":
                self.fill_rect(cx, y, 6, lh, bg); cx += 6
            elif ch == ":":
                cw = COLON_W[size]; d = max(2, cw // 3 + 1)
                self.fill_rect(cx, y, cw + gap, lh, bg)
                self.fill_rect(cx + (cw - d) // 2, y + lh // 2 - d - 2, d, d, fg)
                self.fill_rect(cx + (cw - d) // 2, y + lh // 2 + 2, d, d, fg)
                cx += cw + gap
            else:
                k = size + ch
                if k not in BM:
                    continue
                gw, gh = BM[k][0], BM[k][1]
                if ch == ".":
                    oy = lh - gh
                elif ch in "-/":
                    oy = (lh - gh) // 2
                else:
                    oy = 0
                if oy > 0:
                    self.fill_rect(cx, y, gw, oy, bg)
                if oy + gh < lh:
                    self.fill_rect(cx, y + oy + gh, gw, lh - oy - gh, bg)
                self.draw_bm(k, cx, y + oy, fg, bg, align="L")
                self.fill_rect(cx + gw, y, gap, lh, bg)
                cx += gw + gap
        return tw

    def num_box(self, s, bx, by, bw, fg, bg, size="m", align="C"):
        s = str(s)
        lh = LINE_H[size]
        tw = self.num_width(s, size)
        if align == "C":
            cx = bx + (bw - tw) // 2
        elif align == "R":
            cx = bx + bw - tw
        else:
            cx = bx
        if cx > bx:
            self.fill_rect(bx, by - 2, cx - bx, lh + 4, bg)
        e = cx + tw
        if e < bx + bw:
            self.fill_rect(e, by - 2, bx + bw - e, lh + 4, bg)
        self.fill_rect(cx, by - 2, tw, 2, bg)
        self.fill_rect(cx, by + lh, tw, 2, bg)
        self.draw_num(s, cx, by, fg, bg, size, "L")
        return tw
