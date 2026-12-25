"""Wi-Fi OTA Deploy Tool for ATRONIX VF-01 Pro (Compile .py -> .mpy, gzip HTML, SHA-256 verify, Upload, Reboot & Healthcheck).

Usage:
  python tools/wifi_deploy.py [--host 192.168.4.1] [--pin 4826] [--no-reboot] file1.py file2.html ...
"""
import argparse, base64, gzip, hashlib, json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request

CHUNK_BYTES = 600  # Fits comfortably inside net_web.REQ_MAX = 2048

def api(base, path, data=None, token=None):
    req = urllib.request.Request(base + path, method="POST" if data is not None else "GET")
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("X-Auth", token)
    body = json.dumps(data).encode("utf-8") if data is not None else None
    try:
        with urllib.request.urlopen(req, body, timeout=8) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        msg = e.read().decode("utf-8", "replace")
        raise RuntimeError("HTTP %d on %s: %s" % (e.code, path, msg))

def prepare_file(path, tmp_dir):
    name = os.path.basename(path)
    if name.endswith(".py") and name not in ("main.py", "boot.py"):
        mpy_name = name[:-3] + ".mpy"
        out_path = os.path.join(tmp_dir, mpy_name)
        print("  compiling %s -> %s ..." % (name, mpy_name))
        subprocess.run([sys.executable, "-m", "mpy_cross", "-march=xtensawin", "-O1", path, "-o", out_path], check=True)
        return mpy_name, open(out_path, "rb").read()
    if name == "admin.html":
        gz_name = "admin.html.gz"
        raw = open(path, "rb").read()
        gz_data = gzip.compress(raw, compresslevel=9)
        print("  gzipping %s (%d -> %d bytes)..." % (name, len(raw), len(gz_data)))
        return gz_name, gz_data
    return name, open(path, "rb").read()

def upload_one(base, token, remote_name, data):
    total = len(data)
    digest = hashlib.sha256(data).hexdigest()
    off = 0
    while off < total:
        end = min(total, off + CHUNK_BYTES)
        done = 1 if end >= total else 0
        chunk = base64.b64encode(data[off:end]).decode("ascii")
        payload = {"name": remote_name, "off": off, "data": chunk, "done": done, "size": total}
        if done:
            payload["sha256"] = digest
        res = api(base, "/api/adm/file_put", payload, token=token)
        if not res.get("ok"):
            raise RuntimeError("Upload error on %s: %s" % (remote_name, res))
        off = end
        pct = int(off * 100 / max(1, total))
        print("\r  uploading %-20s %3d%% (%d/%d bytes)" % (remote_name, pct, off, total), end="", flush=True)
    print(" [SHA256 OK]")

def wait_healthy(base, pin):
    print("Waiting for ESP32 reboot & healthcheck...")
    time.sleep(2.5)
    t0 = time.time()
    while time.time() - t0 < 22:
        try:
            with urllib.request.urlopen(base + "/ping", timeout=3) as r:
                if r.read().strip() == b"ok":
                    tok = api(base, "/api/login", {"pin": pin}).get("token", "")
                    st = api(base, "/api/status", token=tok)
                    print("Device ONLINE! Version=%s Uptime=%ds FreeMem=%d" % (
                        st.get("v"), st.get("uptime_s", 0), st.get("mem", 0)))
                    return True
        except Exception:
            time.sleep(1.5)
    print("WARNING: Device did not respond within 22s (if Wi-Fi switched or PC dropped AP, reconnect manually).")
    return False

def main():
    ap = argparse.ArgumentParser(description="Deploy ATRONIX VF-01 Pro updates over Wi-Fi OTA")
    ap.add_argument("--host", default="192.168.4.1", help="ESP32 IP or atronix.local")
    ap.add_argument("--pin", default="4826", help="Engineer PIN")
    ap.add_argument("--no-reboot", action="store_true", help="Do not reboot after upload")
    ap.add_argument("--no-verify", action="store_true", help="Do not wait for post-reboot healthcheck")
    ap.add_argument("files", nargs="+", help="Files to compile & upload (.py, .mpy, .html, .bin, ...)")
    args = ap.parse_args()

    base = "http://" + args.host.strip().rstrip("/")
    print("Connecting to %s ..." % base)
    res = api(base, "/api/login", {"pin": args.pin})
    token = res.get("token")
    if not token:
        raise SystemExit("Login failed: %s" % res)
    print("Login OK.")

    with tempfile.TemporaryDirectory() as tmp:
        for f in args.files:
            rname, data = prepare_file(f, tmp)
            upload_one(base, token, rname, data)

    if not args.no_reboot:
        print("Triggering safe reboot (auto-rollback active for 45s)...")
        api(base, "/api/adm/reboot", {}, token=token)
        if not args.no_verify:
            wait_healthy(base, args.pin)
        else:
            print("Done! Device rebooting.")

if __name__ == "__main__":
    main()
