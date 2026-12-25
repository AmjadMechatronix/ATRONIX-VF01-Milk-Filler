"""Automated Flow Sensor Diagnostic Tool for ESP32 (COM8)"""
import sys, time
import serial

def run_test(port="COM8", duration=15):
    print(f"Connecting to ESP32 on {port}...")
    s = serial.Serial()
    s.port = port
    s.baudrate = 115200
    s.timeout = 0.5
    s.dtr = False
    s.rts = False
    s.open()

    # Enter raw REPL
    for _ in range(4):
        s.write(b"\r\x03")
        time.sleep(0.1)
    s.reset_input_buffer()
    s.write(b"\r\x01")
    time.sleep(0.3)
    out = s.read(512)
    if b"raw REPL" not in out:
        s.write(b"\r\x01")
        time.sleep(0.3)

    code = """
import time
from machine import Pin

p32 = Pin(32, Pin.IN, Pin.PULL_UP)
p34 = Pin(34, Pin.IN)

c32 = 0
c34 = 0

def isr32(p):
    global c32
    c32 += 1

def isr34(p):
    global c34
    c34 += 1

p32.irq(trigger=Pin.IRQ_FALLING, handler=isr32)
p34.irq(trigger=Pin.IRQ_FALLING, handler=isr34)

print('READY')
t0 = time.ticks_ms()
last_print = t0

while time.ticks_diff(time.ticks_ms(), t0) < 15000:
    now = time.ticks_ms()
    if time.ticks_diff(now, last_print) >= 500:
        last_print = now
        print('PULSES|%d|%d|%d|%d' % (c32, p32.value(), c34, p34.value()))
    time.sleep_ms(20)

print('FINAL|%d|%d' % (c32, c34))
"""
    # Send code
    s.write(code.encode("utf-8") + b"\x04")
    time.sleep(0.2)
    
    print("\n" + "=" * 60)
    print("  بدأ الفحص التلقائي لمدة 15 ثانية...")
    print("  انفخ الآن في الحساس بقوة!")
    print("=" * 60 + "\n")
    
    t_end = time.time() + 18
    while time.time() < t_end:
        line = s.readline().decode("utf-8", "ignore").strip()
        if not line:
            continue
        if line.startswith("PULSES|"):
            parts = line.split("|")
            c32, v32, c34, v34 = parts[1], parts[2], parts[3], parts[4]
            print(f"GPIO 32: نبضات={c32:4} (خط={v32})  |  GPIO 34: نبضات={c34:4} (خط={v34})")
        elif line.startswith("FINAL|"):
            parts = line.split("|")
            c32, c34 = int(parts[1]), int(parts[2])
            print("\n" + "=" * 60)
            print("  نتيجة الفحص:")
            if c32 > 0:
                print(f"  [ناجح] الحساس يعمل بامتياز على GPIO 32! (النبضات: {c32})")
            elif c34 > 0:
                print(f"  [ناجح] الحساس يعمل بامتياز على GPIO 34! (النبضات: {c34})")
            else:
                print("  [فشل] لم يتم رصد أي نبضة على 32 أو 34 (النبضات = 0).")
            print("=" * 60)
            break
            
    # Exit raw REPL
    s.write(b"\r\x02")
    s.close()

if __name__ == "__main__":
    run_test()
