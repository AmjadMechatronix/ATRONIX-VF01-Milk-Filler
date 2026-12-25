"""60-Second Live Blow Test for ESP32 Flow Sensor (GPIO 32 & 34)"""
import sys, time
import serial

def main(port="COM8", listen_seconds=60):
    s = serial.Serial()
    s.port = port
    s.baudrate = 115200
    s.timeout = 0.5
    s.dtr = False
    s.rts = False
    s.open()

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

    code = f"""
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

time.sleep(2)
print('START_BLOW')

t0 = time.ticks_ms()
last_p = t0

while time.ticks_diff(time.ticks_ms(), t0) < {listen_seconds * 1000}:
    now = time.ticks_ms()
    if time.ticks_diff(now, last_p) >= 1000:
        last_p = now
        print('LIVE|%d|%d|%d|%d' % (c32, p32.value(), c34, p34.value()))
    time.sleep_ms(20)

print('RESULT|%d|%d' % (c32, c34))
"""
    s.write(code.encode("utf-8") + b"\x04")
    time.sleep(0.2)

    total_32 = 0
    total_34 = 0

    t_end = time.time() + listen_seconds + 8
    while time.time() < t_end:
        line = s.readline().decode("utf-8", "ignore").strip()
        if not line:
            continue
        if line == "START_BLOW":
            print(">>> بدأ التسجيل الآن! خذ راحتك وانفخ الآن! <<<")
        elif line.startswith("LIVE|"):
            parts = line.split("|")
            c32, v32, c34, v34 = int(parts[1]), int(parts[2]), int(parts[3]), int(parts[4])
            total_32, total_34 = c32, c34
            if c32 > 0 or c34 > 0:
                print(f"🎉 ممتاز! تم رصد نبضات: GPIO32={c32} | GPIO34={c34}")
            else:
                print(f"في الانتظار... GPIO32={c32} | GPIO34={c34}")
        elif line.startswith("RESULT|"):
            parts = line.split("|")
            total_32, total_34 = int(parts[1]), int(parts[2])
            break

    print("\n" + "=" * 50)
    print(f"النتيجة النهائية بعد النفخ:")
    print(f"  إجمالي نبضات GPIO 32 = {total_32}")
    print(f"  إجمالي نبضات GPIO 34 = {total_34}")
    print("=" * 50)

    s.write(b"\r\x02")
    s.close()

if __name__ == "__main__":
    main()
