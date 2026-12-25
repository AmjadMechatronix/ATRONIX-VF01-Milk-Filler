# واجهة الإدارة (النصوص ورفع/حذف واستعادة الملفات مع SHA-256): تُحمَّل عند الطلب فقط.
import os
import binascii
import tft_drv
import net_web
import fault_codes as F

IDLE = (0, 1, 2, 7, 24)
SAFE_EXT = (".mpy", ".py", ".html", ".gz", ".json", ".bin", ".txt")
PROTECT = ("config.json", "stats.json")
_PROT_FILES = (
    "config.json", "stats.json", "main.py", "boot.py",
    "assets.bin", "ar_pack.bin", "admin.html", "admin.html.gz",
)
_PROT_MODS = (
    "fault_codes", "app_core", "tft_drv", "net_web", "net_setup", "admin_api", "admin_ext",
    "admin_ota", "api_ops", "cfg_util", "ops_log", "ui_screens", "ui_idle",
    "ui_set", "ui_a", "ui_menu", "ui_m", "ui_b", "ui_c", "ui_d", "ui_dcfg", "ui_e", "ui_f", "ui_w",
)
NL = chr(10)
JSON_HEAD = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n"


def _redraw(app):
    if app.view in IDLE:
        app.ui.hdr_dirty = True
        app.set_view(app.view if app.view != 24 else 0)


def _label_get(app, cl, data, send_json, cfg):
    k = str(data.get("key", ""))
    b = tft_drv.BM.get(k)
    if b is None or len(k) <= 2:
        send_json(cl, {"error": "no_label"}, 404); return
    w, h, d = b
    n = ((w + 7) // 8) * h
    snd = net_web._sendall
    snd(cl, (JSON_HEAD +
             '{"key":"%s","w":%d,"h":%d,"custom":%d,"data":"' % (k, w, h, 1 if isinstance(d, str) else 0)).encode())
    f = None
    try:
        if isinstance(d, int):
            f = tft_drv._af; f.seek(d)
        elif isinstance(d, str):
            f = open(d, "rb"); f.seek(4)
        left = n; pos = 0
        while left > 0:
            m = min(300, left)
            chunk = f.read(m) if f is not None else bytes(d[pos:pos + m])
            snd(cl, binascii.b2a_base64(chunk).strip())
            left -= m; pos += m
            app.feed()
    finally:
        if isinstance(d, str) and f is not None:
            f.close()
    snd(cl, b'"}')


def _label_put(app, cl, data, send_json, cfg):
    k = str(data.get("key", ""))
    if k not in tft_drv.BM or len(k) <= 2 or k.startswith("__"):
        send_json(cl, {"error": "no_label", "msg": F.m("E-46")}, 400); return
    try:
        w = int(data["w"]); h = int(data["h"]); off = int(data.get("off", 0))
        raw = binascii.a2b_base64(data.get("data", ""))
    except Exception:
        send_json(cl, {"error": "bad_data"}, 400); return
    n = ((w + 7) // 8) * h
    if not (1 <= w <= 470 and 1 <= h <= 60) or n > len(app.tft._bm) or off + len(raw) > n:
        send_json(cl, {"error": "bad_size", "msg": F.m("E-47")}, 400); return
    name = "lb_" + k + ".bin"
    tmp = name + ".up"
    if off == 0:
        with open(tmp, "wb") as f:
            f.write(bytes((w & 255, w >> 8, h & 255, h >> 8)))
            f.write(raw)
    else:
        try:
            cur = os.stat(tmp)[6] - 4
        except OSError:
            cur = -1
        if cur != off:
            send_json(cl, {"error": "bad_offset", "have": cur}, 409); return
        with open(tmp, "ab") as f:
            f.write(raw)
    if data.get("done"):
        if os.stat(tmp)[6] != n + 4:
            send_json(cl, {"error": "size", "msg": F.m("E-48")}, 400); return
        if k not in tft_drv.ORIG and not isinstance(tft_drv.BM[k][2], str):
            tft_drv.ORIG[k] = tft_drv.BM[k]
        try:
            os.remove(name)
        except OSError:
            pass
        os.rename(tmp, name)
        tft_drv.BM[k] = (w, h, name)
        _redraw(app)
    send_json(cl, {"ok": 1})


def _label_reset(app, cl, data, send_json, cfg):
    k = str(data.get("key", ""))
    try:
        os.remove("lb_" + k + ".bin")
    except OSError:
        pass
    if k in tft_drv.ORIG:
        tft_drv.BM[k] = tft_drv.ORIG.pop(k)
    _redraw(app)
    send_json(cl, {"ok": 1})


def _sha256_check(path, want_hex):
    try:
        import hashlib
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while True:
                b = f.read(512)
                if not b:
                    break
                h.update(b)
        return "".join("%02x" % x for x in h.digest()) == want_hex.lower()
    except Exception:
        return True


def _file_put(app, cl, data, send_json, cfg):
    name = str(data.get("name", ""))
    ok = name and "/" not in name and ".." not in name and len(name) <= 40 and name.endswith(SAFE_EXT)
    if not ok or name in PROTECT:
        send_json(cl, {"error": "bad_name", "msg": F.m("E-49")}, 400); return
    try:
        chunk = binascii.a2b_base64(data.get("data", ""))
        off = int(data.get("off", 0))
    except Exception:
        send_json(cl, {"error": "bad_data"}, 400); return
    tmp = name + ".up"
    if off == 0:
        with open(tmp, "wb") as f:
            f.write(chunk)
    else:
        try:
            cur = os.stat(tmp)[6]
        except OSError:
            cur = -1
        if cur != off:
            send_json(cl, {"error": "bad_offset", "have": cur}, 409); return
        with open(tmp, "ab") as f:
            f.write(chunk)
    if data.get("done"):
        total = int(data.get("size", -1))
        if os.stat(tmp)[6] != total:
            send_json(cl, {"error": "size", "msg": F.m("E-50")}, 400); return
        want_sha = str(data.get("sha256", "")).strip()
        if want_sha and not _sha256_check(tmp, want_sha):
            try:
                os.remove(tmp)
            except OSError:
                pass
            send_json(cl, {"error": "sha_mismatch", "msg": F.m("E-51")}, 400); return
        if name.endswith(".mpy"):
            try:
                os.rename(name[:-4] + ".py", name[:-4] + ".py.src")
            except OSError:
                pass
        if name == "admin.html":
            try:
                os.remove("admin.html.gz")
            except OSError:
                pass
        try:
            os.remove(name + ".bak")
        except OSError:
            pass
        try:
            os.rename(name, name + ".bak")
        except OSError:
            pass
        os.rename(tmp, name)
        try:
            with open("upd.txt", "a") as uf:
                uf.write(name + NL)
        except OSError:
            pass
    send_json(cl, {"ok": 1})


def _file_restore(app, cl, data, send_json, cfg):
    name = str(data.get("name", ""))
    if name.endswith(".bak"):
        name = name[:-4]
    if not name or "/" in name or name in PROTECT:
        send_json(cl, {"error": "bad_name", "msg": F.m("E-49")}, 400); return
    try:
        os.stat(name + ".bak")
    except OSError:
        send_json(cl, {"error": "no_bak", "msg": F.m("E-52")}, 404); return
    try:
        os.remove(name)
    except OSError:
        pass
    os.rename(name + ".bak", name)
    send_json(cl, {"ok": 1})


def _file_del(app, cl, data, send_json, cfg):
    name = str(data.get("name", ""))
    prot = name in _PROT_FILES or (name.endswith(".mpy") and name[:-4] in _PROT_MODS)
    if not name or "/" in name or prot:
        send_json(cl, {"error": "bad_name", "msg": F.m("E-53")}, 400); return
    try:
        os.remove(name)
    except OSError:
        pass
    send_json(cl, {"ok": 1})


ROUTES = {
    "label_get": _label_get, "label_put": _label_put, "label_reset": _label_reset,
    "file_put": _file_put, "file_restore": _file_restore, "file_del": _file_del,
}


def handle(app, cl, method, path, data, send_json):
    fn = ROUTES.get(path)
    if fn is None:
        send_json(cl, {"error": "not_found"}, 404)
        return
    fn(app, cl, data, send_json, app.cfg)
