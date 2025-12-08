import time, sys
from components.hardware.pca9685 import create_pca

print("Starting SAFE servo test...")
pca = create_pca()
PAN_CH = 1
TILT_CH = 0

# safer (not extreme) pulses
PAN_VALUES = [580, 1200, 1790, 2200, 2400]
TILT_VALUES = [1200, 1500, 1725, 2000, 2250]

def safe_move(ch, us, tries=4):
    delay = 1.0
    for attempt in range(1, tries+1):
        try:
            print(f"[try {attempt}] ch {ch} -> {us}us")
            pca.set_servo_us(ch, us)
            time.sleep(1.5)   # give servo time to move & bus to settle
            return True
        except OSError as e:
            print("  I/O error:", e)
            time.sleep(delay)
            delay *= 2
        except Exception as e:
            print("  Other error:", type(e).__name__, e)
            time.sleep(0.5)
    print("  FAILED to move ch", ch)
    return False

# Pan sweep
print("Testing PAN")
for us in PAN_VALUES:
    safe_move(PAN_CH, us)

# Tilt sweep
print("Testing TILT")
for us in TILT_VALUES:
    safe_move(TILT_CH, us)

print("SAFE test done.")
