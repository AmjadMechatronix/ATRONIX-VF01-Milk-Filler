"""Tiny MicroPython raw-REPL tool (pyserial).
usage:
  mpy.py PORT ls
  mpy.py PORT get REMOTE LOCAL
  mpy.py PORT put LOCAL [REMOTE] ...      (several LOCAL files allowed)
  mpy.py PORT exec "code"
  mpy.py PORT reset SECONDS               (soft reset, print boot output)
"""
import sys, time, binascii, os
import serial

def open_port(port):
    s = serial.Serial()
    s.port = port; s.baudrate = 115200; s.timeout = 0.2
    s.dtr = False; s.rts = False
    s.open()
    return s

_pend = [b""]

def read_until(s, marker, timeout=10):
    # buffered: bytes after the marker are kept for the next call
    buf = _pend[0]; t0 = time.time()
    while True:
        i = buf.find(marker)
        if i >= 0:
            _pend[0] = buf[i + len(marker):]
            return buf[:i + len(marker)]
        if time.time() - t0 > timeout:
            break
        d = s.read(256)
        if d:
            buf += d
    _pend[0] = b""
    raise TimeoutError("waiting for %r, got %r" % (marker, buf[-300:]))

def enter_raw(s):
    for _ in range(4):
        s.write(b"\r\x03"); time.sleep(0.15)
    s.reset_input_buffer(); _pend[0] = b""
    s.write(b"\r\x01")
    read_until(s, b"raw REPL; CTRL-B to exit\r\n>", 5)

def exec_raw(s, code, timeout=30):
    s.write(code.encode() if isinstance(code, str) else code)
    s.write(b"\x04")
    read_until(s, b"OK", 5)
    out = read_until(s, b"\x04", timeout)[:-1]
    err = read_until(s, b"\x04", timeout)[:-1]
    read_until(s, b">", 5)
    if err.strip():
        raise RuntimeError(out.decode("utf-8", "replace") + "\n" + err.decode("utf-8", "replace"))
    return out.decode("utf-8", "replace")

def put(s, local, remote):
    data = open(local, "rb").read()
    exec_raw(s, "import binascii\nf=open(%r,'wb')\nw=f.write\nd=binascii.a2b_base64" % (remote + ".up"))
    for i in range(0, len(data), 768):
        chunk = binascii.b2a_base64(data[i:i + 768]).strip()
        exec_raw(s, b"w(d(b'" + chunk + b"'))")
    exec_raw(s, "f.close()\nimport os\ntry:\n os.remove(%r)\nexcept OSError:\n pass\nos.rename(%r,%r)" % (remote, remote + ".up", remote))
    sz = exec_raw(s, "import os\nprint(os.stat(%r)[6])" % remote).strip()
    ok = int(sz) == len(data)
    print("put %-16s -> %-16s %6d bytes %s" % (os.path.basename(local), remote, len(data), "OK" if ok else "SIZE MISMATCH " + sz))
    if not ok:
        raise SystemExit(2)

def get(s, remote, local):
    out = exec_raw(s, "import binascii\nf=open(%r,'rb')\nwhile 1:\n b=f.read(512)\n if not b: break\n print(binascii.b2a_base64(b).decode().strip())\nf.close()" % remote, 60)
    data = b"".join(binascii.a2b_base64(l) for l in out.split() if l)
    open(local, "wb").write(data)
    print("get %-16s -> %s %d bytes" % (remote, local, len(data)))

def main():
    port, cmd = sys.argv[1], sys.argv[2]
    s = open_port(port)
    try:
        if cmd == "reset":
            secs = float(sys.argv[3]) if len(sys.argv) > 3 else 15
            enter_raw(s)
            s.write(b"\x02"); time.sleep(0.1)       # back to friendly REPL
            s.reset_input_buffer()
            s.write(b"\x04")                         # soft reset -> runs main.py
            t0 = time.time()
            while time.time() - t0 < secs:
                d = s.read(512)
                if d:
                    sys.stdout.write(d.decode("utf-8", "replace")); sys.stdout.flush()
            return
        if cmd == "monitor":
            secs = float(sys.argv[3]) if len(sys.argv) > 3 else 30
            t0 = time.time()
            while time.time() - t0 < secs:
                d = s.read(512)
                if d:
                    sys.stdout.write(d.decode("ascii", "replace")); sys.stdout.flush()
            return
        if cmd == "hardreset":
            # machine.reset() and print everything the board says while booting
            secs = float(sys.argv[3]) if len(sys.argv) > 3 else 15
            enter_raw(s)
            s.write(b"import machine\nmachine.reset()\n\x04")
            t0 = time.time()
            while time.time() - t0 < secs:
                d = s.read(512)
                if d:
                    sys.stdout.write(d.decode("utf-8", "replace")); sys.stdout.flush()
            return
        enter_raw(s)
        if cmd == "ls":
            print(exec_raw(s, "import os\nfor n in sorted(os.listdir()):\n print('%-22s %8d' % (n, os.stat(n)[6]))\nprint('free', os.statvfs('/')[0]*os.statvfs('/')[3])"))
        elif cmd == "get":
            get(s, sys.argv[3], sys.argv[4])
        elif cmd == "put":
            for local in sys.argv[3:]:
                put(s, local, os.path.basename(local))
        elif cmd == "exec":
            print(exec_raw(s, sys.argv[3], 120))
        s.write(b"\x02")
    finally:
        s.close()

if __name__ == "__main__":
    main()
