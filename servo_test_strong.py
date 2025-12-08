import time
from components.hardware.pca9685 import create_pca

print("Initializing PCA9685 (servo mode)...")
pca = create_pca()
print("PCA Ready.")

PAN_CH = 1
TILT_CH = 0

PAN_MIN = 580
PAN_CENTER = 1790
PAN_MAX = 3000

TILT_MIN = 1200
TILT_CENTER = 1725
TILT_MAX = 2250

def move(ch, us):
    print(f"Channel {ch} ? {us}us")
    pca.set_servo_us(ch, us)
    time.sleep(3)

print("\\n=== TESTING PAN SERVO (Channel 1) ===")
for us in (PAN_MIN, PAN_CENTER, PAN_MAX, PAN_CENTER):
    move(PAN_CH, us)

print("\\n=== TESTING TILT SERVO (Channel 0) ===")
for us in (TILT_MIN, TILT_CENTER, TILT_MAX, TILT_CENTER):
    move(TILT_CH, us)

print("\\nDone.")
