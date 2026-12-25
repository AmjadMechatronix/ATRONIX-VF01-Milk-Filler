# تشغيل الشبكة (نقطة الجهاز، شبكة المحل، الخادم): يُحمَّل عند الإقلاع أو إعادة
# الاتصال فقط ثم يُحذف من الذاكرة. الحالة نفسها محفوظة في net_web.
import gc
import time
import socket
import network
import net_web as N

def wifi_stop_all():
    N.dns_stop()
    for iface in (N.ap, N.sta):
        if iface is not None:
            try:
                iface.disconnect()
            except Exception:
                pass
            try:
                iface.active(False)
            except Exception:
                pass
    for kind in (network.AP_IF, network.STA_IF):
        try:
            i = network.WLAN(kind)
            if i.active():
                i.active(False)
        except Exception:
            pass
    N.ap = None
    N.sta = None
    N.net_mode = "offline"
    N.sta_fail_since = 0
    gc.collect()

def _scan_networks(feed_fn):
    s = None
    try:
        s = network.WLAN(network.STA_IF)
        s.active(True)
        feed_fn()
        res = s.scan()
        feed_fn()
        load = {1: 0, 6: 0, 11: 0}
        for n in res:
            for c in load:
                if abs(n[2] - c) < 5:
                    load[c] += max(1, 100 + n[3])
        best = N.AP_CHANNEL
        for c in load:
            if load[c] < load[best]:
                best = c
        N.AP_CHANNEL = best
        print("AP channel load", load, "->", best)
        res = sorted(res, key=lambda r: -r[3])
        nets = []
        names = []
        for n in res:
            name = n[0].decode("utf-8", "ignore")
            if name and name not in names:
                names.append(name)
                nets.append([name, n[3]])
            if len(nets) >= 15:
                break
        N.scan_cache = nets
    except Exception as e:
        print("scan:", e)
    try:
        if s is not None:
            s.active(False)
    except Exception:
        pass
    s = None
    gc.collect()

def _stop_sta():
    try:
        s = N.sta if N.sta is not None else network.WLAN(network.STA_IF)
        if s.active():
            try:
                s.disconnect()
            except Exception:
                pass
            s.active(False)
    except Exception:
        pass
    N.sta = None
    N.sta_fail_since = 0

def start_setup_ap(feed_fn, scan=False):
    _stop_sta()
    N._set_hostname()
    feed_fn()
    if scan:
        _scan_networks(feed_fn)
    try:
        N.ap = network.WLAN(network.AP_IF)
        if not N.ap.active():
            N.ap.active(True)
        pwd = N.AP_PASS if N.AP_PASS and len(N.AP_PASS) >= 8 else ""
        want = network.AUTH_WPA_WPA2_PSK if pwd else network.AUTH_OPEN
        cur = ""; cur_auth = -1; cur_ch = 0
        try:
            cur = N.ap.config("essid"); cur_auth = N.ap.config("authmode"); cur_ch = N.ap.config("channel")
        except Exception:
            pass
        if cur != N.AP_SSID or cur_auth != want or cur_ch != N.AP_CHANNEL or pwd:
            try:
                if pwd:
                    N.ap.config(essid=N.AP_SSID, password=pwd, authmode=want, channel=N.AP_CHANNEL)
                else:
                    N.ap.config(essid=N.AP_SSID, authmode=want, channel=N.AP_CHANNEL)
            except Exception:
                if pwd:
                    N.ap.config(essid=N.AP_SSID, password=pwd, authmode=want)
                else:
                    N.ap.config(essid=N.AP_SSID, authmode=want)
            try:
                N.ap.config(max_clients=2)   # كان 4: كل مقعد يحجز مخازن Wi-Fi من ذاكرة النظام
            except Exception:
                pass
            # قدرة الإرسال الافتراضية (~20dBm) تسحب نبضات 300-400mA من خط 3.3V،
            # وهو نفس الخط الذي تتغذى منه الشاشة عبر منظّم اللوحة. 11dBm تكفي
            # لبوابة إعداد على بعد أمتار وتقطع النبضة إلى أقل من النصف.
            try:
                N.ap.config(txpower=11)
            except Exception as e:
                print("txpower:", e)
        try:
            ipc = N.ap.ifconfig()
            if ipc[3] != ipc[0]:
                N.ap.ifconfig((ipc[0], ipc[1], ipc[0], ipc[0]))
        except Exception as e:
            print("AP dns:", e)
        time.sleep_ms(120)
        N.net_mode = "ap"
        N.ap_since_ms = time.ticks_ms()
        N.net_last_error = ""
        N.dns_start()
        gc.collect()
        return True
    except Exception as e:
        print("AP err:", e)
        N.net_last_error = str(e)
        return False

def start_station(ssid, password, feed_fn):
    N.dns_stop()
    _stop_sta()
    N._set_hostname()
    gc.collect()
    try:
        N.sta = network.WLAN(network.STA_IF)
        if not N.sta.active():
            N.sta.active(True)
        # إيقاف نقطة الوصول بعد تفعيل المحطة للحفاظ على ذاكرة Wi-Fi وتحرير ذاكرة AP
        try:
            ap = N.ap if N.ap is not None else network.WLAN(network.AP_IF)
            if ap.active():
                ap.active(False)
        except Exception:
            pass
        N.ap = None
        try:
            N.sta.config(pm=N.sta.PM_NONE)
        except Exception:
            pass
        try:
            N.sta.disconnect()
        except Exception:
            pass
        N.sta.connect(ssid, password)
        N.net_mode = "sta"
        for _ in range(N.STA_TRY_COUNT):
            if N.sta.isconnected():
                N.sta_fail_since = 0
                N.net_last_error = ""
                gc.collect()
                print("WiFi connected:", ssid, "IP:", N.sta.ifconfig()[0], "->", "http://%s.local" % N.HOSTNAME)
                return True
            feed_fn()
            time.sleep_ms(250)
        raise OSError("STA timeout")
    except Exception as e:
        N.net_last_error = str(e) or "STA failed"
        print("STA err:", e)
        wifi_stop_all()
        start_setup_ap(feed_fn, scan=False)
        return False

def connect_wifi(cfg, feed_fn):
    ssid = str(cfg.get("wifi_ssid", "")).strip()
    if not ssid:
        return start_setup_ap(feed_fn, scan=False)
    return start_station(ssid, str(cfg.get("wifi_pass", "")), feed_fn)

def start_server():
    gc.collect()
    for _ in range(20):
        if N.get_ip_str() != "0.0.0.0":
            break
        time.sleep_ms(100)
    for port in (80, 8080, 8081):
        stage = "socket"
        try:
            if N.srv is not None:
                try:
                    N.srv.close()
                except Exception:
                    pass
                N.srv = None
            N.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                N.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            except Exception:
                pass
            stage = "bind"
            N.srv.bind(("0.0.0.0", port))
            stage = "listen"
            N.srv.listen(6)
            stage = "nonblock"
            N.srv.setblocking(False)
            N.srv_port = port
            print("HTTP ready:", N.get_ip_str(), port)
            return True
        except Exception as e:
            print("HTTP retry", stage, port, ":", e)
            try:
                if N.srv is not None:
                    N.srv.close()
            except Exception:
                pass
            N.srv = None
            N.srv_port = 0
            gc.collect()
            time.sleep_ms(350)
    print("HTTP offline")
    return False


_OK204 = b"HTTP/1.1 204 No Content\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n"
_CAPTIVE = ("/generate_204", "/gen_204", "/hotspot-detect.html", "/library/test/success.html",
            "/connecttest.txt", "/ncsi.txt", "/redirect", "/canonical.html", "/success.txt")


def ap_captive(cl, path, raw_host, cfg):
    host = raw_host.split(":")[0]
    valid = (N.get_ip_str(), N.HOSTNAME, N.HOSTNAME + ".local", "smartmilk", "smartmilk.local")
    if path in _CAPTIVE:
        if host and host not in valid and not cfg.get("portal", 1):
            if path in ("/generate_204", "/gen_204"):
                N._sendall(cl, _OK204)
            elif path in ("/hotspot-detect.html", "/library/test/success.html"):
                body = "<HTML><HEAD><TITLE>Success</TITLE></HEAD><BODY>Success</BODY></HTML>"
                N._sendall(cl, ("HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s" % (len(body), body)).encode())
            else:
                body = "success" + chr(10)
                N._sendall(cl, ("HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s" % (len(body), body)).encode())
            return True
        N._sendall(cl, ("HTTP/1.1 302 Found\r\nLocation: http://%s/\r\nCache-Control: no-store\r\nContent-Length: 0\r\nConnection: close\r\n\r\n" % N.get_ip_str()).encode())
        return True
    if host and host not in valid:
        N._sendall(cl, ("HTTP/1.1 302 Found\r\nLocation: http://%s/\r\nCache-Control: no-store\r\nContent-Length: 0\r\nConnection: close\r\n\r\n" % N.get_ip_str()).encode())
        return True
    return False
