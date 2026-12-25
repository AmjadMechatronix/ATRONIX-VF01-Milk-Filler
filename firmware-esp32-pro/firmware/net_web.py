import gc
import os
import time
import json
import socket
import network
import tft_drv
import fault_codes as F

AP_SSID  = "ATRONIX-VF01"
AP_PASS  = ""            # فارغ = مفتوحة، أو 8–32 حرفاً لـ WPA2-PSK من الإعدادات
HOSTNAME = "atronix"
AP_CHANNEL = 6
STA_RETRY_MS = (180000, 600000, 1800000, 3600000)
LOG = True

LOGIN_MAX_FAIL  = 5
LOGIN_LOCK_MS   = 60000
AUTH_TIMEOUT_MS = 2 * 60 * 60 * 1000
MAX_SESSIONS    = 3
STA_TRY_COUNT   = 32
STA_FALLBACK_MS = 30000

ap = None
sta = None
net_mode = "offline"
scan_cache = []
ap_since_ms = 0
sessions = {}
login_fail = 0
login_lock_until = 0
srv = None
srv_port = 0
last_net_check = 0
last_req_ms = 0
sta_fail_since = 0
net_last_error = ""
sta_tries = 0

def _set_hostname():
    try:
        network.hostname(HOSTNAME)
    except Exception:
        pass

# ---------- Captive portal ----------
dns_sock = None

def _ns_run(fn, *a):
    gc.collect()
    import net_setup
    try:
        return getattr(net_setup, fn)(*a)
    finally:
        import sys
        sys.modules.pop("net_setup", None)
        gc.collect()

def start_setup_ap(feed_fn, scan=False):
    return _ns_run("start_setup_ap", feed_fn, scan)

def connect_wifi(cfg, feed_fn):
    return _ns_run("connect_wifi", cfg, feed_fn)

def start_server():
    return _ns_run("start_server")

def dns_start():
    global dns_sock
    if dns_sock is not None:
        return
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", 53))
        s.setblocking(False)
        dns_sock = s
    except Exception as e:
        print("DNS:", e)

def dns_stop():
    global dns_sock
    try:
        if dns_sock is not None:
            dns_sock.close()
    except Exception:
        pass
    dns_sock = None

dns_retry_ms = 0

def dns_tick():
    global dns_retry_ms
    if dns_sock is None:
        if net_mode == "ap" and time.ticks_diff(time.ticks_ms(), dns_retry_ms) >= 5000:
            dns_retry_ms = time.ticks_ms()
            gc.collect()
            dns_start()
        return
    for _ in range(4):
        try:
            q, addr = dns_sock.recvfrom(256)
        except OSError:
            return
        try:
            if len(q) < 12:
                continue
            i = 12
            while i < len(q) and q[i]:
                i += q[i] + 1
            qend = i + 5
            if qend > len(q):
                continue
            qtype = q[i + 1:i + 3]
            if qtype == b"\x00\x01":
                ip = bytes(int(x) for x in get_ip_str().split("."))
                r = (q[:2] + b"\x81\x80" + q[4:6] + b"\x00\x01\x00\x00\x00\x00" + q[12:qend]
                     + b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04" + ip)
            else:
                r = q[:2] + b"\x81\x80" + q[4:6] + b"\x00\x00\x00\x00\x00\x00" + q[12:qend]
            dns_sock.sendto(r, addr)
            if LOG:
                print("DNS", addr[0])
        except Exception:
            pass

def wifi_connected():
    try:
        return sta is not None and sta.isconnected()
    except Exception:
        return False

def get_ip_str():
    try:
        if wifi_connected():
            return sta.ifconfig()[0]
        if ap is not None and ap.active():
            return ap.ifconfig()[0]
    except Exception:
        pass
    return "0.0.0.0"

def get_net_error():
    return net_last_error

def get_rssi():
    try:
        if wifi_connected():
            return sta.status("rssi")
    except Exception:
        pass
    return 0

def ap_clients():
    try:
        return len(ap.status("stations")) if ap is not None else 0
    except Exception:
        return 1

def _new_token():
    try:
        rnd = os.urandom(16)
    except Exception:
        import random
        rnd = bytes([random.getrandbits(8) for _ in range(16)])
    return "".join("%02x" % b for b in rnd)

def _is_auth(token):
    if not token:
        return False
    last = sessions.get(token)
    if last is None:
        return False
    now = time.ticks_ms()
    if time.ticks_diff(now, last) > AUTH_TIMEOUT_MS:
        del sessions[token]
        return False
    sessions[token] = now
    return True

def drop_idle_sessions():
    """تُسقط الجلسات المنتهية. تُستدعى عند شحّ ذاكرة النظام قبل إعادة التشغيل:
    كل جلسة رمز ووقت، والجلسات الميتة تبقى حتى يُطلب رمزها مرة أخرى."""
    now = time.ticks_ms()
    dead = [k for k, t in sessions.items() if time.ticks_diff(now, t) > AUTH_TIMEOUT_MS]
    for k in dead:
        del sessions[k]
    return len(dead)


def _sendall(cl, data):
    try:
        cl.sendall(data)
    except AttributeError:
        cl.write(data)

REASONS = {
    200: "OK", 304: "Not Modified", 400: "Bad Request", 401: "Unauthorized",
    404: "Not Found", 405: "Method Not Allowed", 409: "Conflict", 429: "Too Many Requests"
}

def send_json(cl, obj, status=200):
    _sendall(cl, ("HTTP/1.1 %d %s\r\nContent-Type: application/json\r\n"
                  "Cache-Control: no-store\r\nConnection: close\r\n\r\n{"
                  % (status, REASONS.get(status, "OK"))).encode())
    first = True
    for k in obj:
        v = obj[k]
        _sendall(cl, ('%s"%s":' % ("" if first else ",", k)).encode())
        first = False
        if isinstance(v, list) and len(v) > 8:
            _sendall(cl, b"[")
            for i in range(0, len(v), 8):
                part = json.dumps(v[i:i + 8])
                _sendall(cl, (("," if i else "") + part[1:-1]).encode())
            _sendall(cl, b"]")
        elif isinstance(v, str) and len(v) > 600:
            _sendall(cl, b'"')
            for i in range(0, len(v), 600):
                _sendall(cl, v[i:i + 600].encode())
            _sendall(cl, b'"')
        else:
            _sendall(cl, json.dumps(v).encode())
    _sendall(cl, b"}")

def serve_dash(cl, hdrs, tft):
    if hdrs.get("if-none-match", "") == tft_drv.DASH_ETAG:
        _sendall(cl, ("HTTP/1.1 304 Not Modified\r\nETag: %s\r\nConnection: close\r\n\r\n" % tft_drv.DASH_ETAG).encode())
        return
    head = (
        "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Encoding: gzip\r\n"
        "Content-Length: %d\r\nCache-Control: no-cache\r\nETag: %s\r\nConnection: close\r\n\r\n"
    ) % (tft_drv.DASH_LEN, tft_drv.DASH_ETAG)
    _sendall(cl, head.encode())
    buf = tft._bm; mv = tft._bmv
    left = tft_drv.DASH_LEN; pos = tft_drv.DASH_OFF
    while left > 0:
        n = min(left, len(buf))
        tft_drv._af.seek(pos)
        tft_drv._af.readinto(mv[:n])
        _sendall(cl, mv[:n])
        pos += n; left -= n

def serve_file(cl, name, tft):
    gz = False
    try:
        size = os.stat(name + ".gz")[6]
        f = open(name + ".gz", "rb")
        gz = True
    except Exception:
        try:
            size = os.stat(name)[6]
            f = open(name, "rb")
        except Exception:
            _sendall(cl, b"HTTP/1.1 404 Not Found\r\nContent-Type: text/plain\r\nConnection: close\r\n\r\npage missing")
            return
    try:
        _sendall(cl, ("HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\n%s"
                      "Content-Length: %d\r\nCache-Control: no-cache\r\nConnection: close\r\n\r\n"
                      % ("Content-Encoding: gzip\r\n" if gz else "", size)).encode())
        mv = tft._bmv
        while True:
            n = f.readinto(mv)
            if not n:
                break
            _sendall(cl, mv[:n])
    finally:
        f.close()

REQ_MAX = 2048
_req = bytearray(REQ_MAX)
_reqv = memoryview(_req)
WANT_HDRS = ("host", "content-length", "x-auth", "if-none-match")
CRLF = "\r\n"
HDR_END = b"\r\n\r\n"

def _rx(cl, n, end):
    d = cl.recv(min(1024, end - n))
    if not d:
        return 0
    k = len(d)
    _reqv[n:n + k] = d
    return k

def _read_req(cl, fast=False):
    cl.settimeout(0.12 if fast else 0.25)
    n = 0
    i = -1
    while i < 0:
        if n >= REQ_MAX:
            return None
        k = _rx(cl, n, REQ_MAX)
        if not k:
            return None
        n += k
        i = _req.find(HDR_END, 0, n)
    head = bytes(_reqv[:i]).decode("utf-8", "ignore")
    lines = head.split(CRLF)
    rl = lines[0].split(" ")
    method = rl[0]
    path = rl[1] if len(rl) > 1 else "/"
    q = path.find("?")
    if q >= 0:
        path = path[:q]
    hdrs = {}
    for ln in lines[1:]:
        j = ln.find(":")
        if j > 0:
            key = ln[:j].strip().lower()
            if key in WANT_HDRS:
                hdrs[key] = ln[j + 1:].strip()
    lines = None; head = None
    try:
        clen = int(hdrs.get("content-length", "0"))
    except Exception:
        clen = 0
    b0 = i + 4
    if clen <= 0 or b0 + clen > REQ_MAX:
        return method, path, hdrs, {}
    while n < b0 + clen:
        k = _rx(cl, n, b0 + clen)
        if not k:
            break
        n += k
    data = {}
    try:
        data = json.loads(bytes(_reqv[b0:n]))
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    return method, path, hdrs, data

def wifi_scan_json(cl):
    if wifi_connected():
        nets = []; names = []
        try:
            for n in sorted(sta.scan(), key=lambda r: -r[3]):
                s = n[0].decode("utf-8", "ignore")
                if s and s not in names:
                    names.append(s); nets.append([s, n[3]])
                if len(nets) >= 15:
                    break
        except Exception:
            pass
        send_json(cl, {"nets": nets, "cached": 0})
        return
    send_json(cl, {"nets": scan_cache, "cached": 1})

def handle_http(app):
    global login_fail, login_lock_until
    dns_tick()
    if srv is None:
        return
    try:
        cl, _ = srv.accept()
        global last_req_ms
        last_req_ms = time.ticks_ms()
    except OSError:
        return
    try:
        pouring = (app.view == 3)   # V_POUR
        req = _read_req(cl, fast=pouring)
        if req is None:
            return
        cl.settimeout(0.8 if pouring else 3.0)
        method, path, hdrs, data = req
        if LOG:
            print("HTTP", method, hdrs.get("host", ""), path)
        if net_mode == "ap":
            if _ns_run("ap_captive", cl, path, hdrs.get("host", ""), app.cfg):
                return
        if not path.startswith("/api/"):
            if path == "/ping":
                _sendall(cl, b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok")
            elif path == "/favicon.ico":
                _sendall(cl, b"HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n")
            elif path == "/old":
                serve_dash(cl, hdrs, app.tft)
            else:
                serve_file(cl, "admin.html", app.tft)
            return
        if path == "/api/login":
            now = time.ticks_ms()
            if login_lock_until and time.ticks_diff(login_lock_until, now) > 0:
                send_json(cl, {"error": "locked", "wait": time.ticks_diff(login_lock_until, now) // 1000 + 1}, 429)
                return
            if method == "POST" and str(data.get("pin", "")) == app.cfg["admin_pin"]:
                login_fail = 0; login_lock_until = 0
                if len(sessions) >= MAX_SESSIONS:
                    oldest = None
                    for k in sessions:
                        if oldest is None or time.ticks_diff(sessions[k], sessions[oldest]) < 0:
                            oldest = k
                    del sessions[oldest]
                tok = _new_token(); sessions[tok] = now
                send_json(cl, {"ok": 1, "token": tok})
                return
            login_fail += 1
            left = LOGIN_MAX_FAIL - login_fail
            if left <= 0:
                login_fail = 0; login_lock_until = time.ticks_add(now, LOGIN_LOCK_MS)
                send_json(cl, {"error": "locked", "wait": LOGIN_LOCK_MS // 1000}, 429)
                return
            send_json(cl, {"error": "invalid_pin", "left": left}, 401)
            return
        token = hdrs.get("x-auth", "")
        if not _is_auth(token):
            send_json(cl, {"auth_required": 1}, 401)
            return
        if path == "/api/logout":
            try:
                del sessions[token]
            except Exception:
                pass
            send_json(cl, {"ok": 1})
            return
        app.handle_api(cl, method, path, data, send_json, wifi_scan_json)
    except Exception as e:
        print("HTTP:", e)
    finally:
        try:
            cl.close()
        except Exception:
            pass

def wifi_tick(now, app):
    global last_net_check, sta_fail_since, net_last_error, sta_tries
    if time.ticks_diff(now, last_net_check) < 20000:
        return
    last_net_check = now
    ssid = app.cfg["wifi_ssid"]
    if net_mode == "sta" and sta is not None and ssid:
        try:
            if sta.isconnected():
                sta_fail_since = 0
                return
            if not sta_fail_since:
                sta_fail_since = now
            status = sta.status()
            if status != network.STAT_CONNECTING:
                sta.connect(ssid, app.cfg["wifi_pass"])
            if time.ticks_diff(now, sta_fail_since) >= STA_FALLBACK_MS:
                net_last_error = F.m("E-61")
                print("STA fallback: AP")
                start_setup_ap(app.feed, scan=False)
        except Exception:
            net_last_error = F.m("E-62")
    elif net_mode == "ap" and ssid and app.view == app.V_CHOOSE:
        wait = STA_RETRY_MS[min(sta_tries, len(STA_RETRY_MS) - 1)]
        if (time.ticks_diff(now, ap_since_ms) > wait and ap_clients() == 0
                and time.ticks_diff(now, last_req_ms) > 600000):
            sta_tries += 1
            app.reconnect_with_ui(False, True)
            if wifi_connected():
                sta_tries = 0
