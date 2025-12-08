import time, math
from components.hardware.pca9685 import create_pca
from pathlib import Path
import yaml

# load limits from config.yaml if present
cfg = {}
p = Path("config.yaml")
if p.exists():
    cfg = yaml.safe_load(p.read_text()) or {}
servos = cfg.get("servos", {})
PAN = servos.get("pan", {})
TILT = servos.get("tilt", {})

PAN_CH = PAN.get("channel", 1)
TILT_CH = TILT.get("channel", 0)

PAN_MIN = PAN.get("min_us", 580)
PAN_CENTER = PAN.get("center_us", 1790)
PAN_MAX = PAN.get("max_us", 3000)

TILT_MIN = TILT.get("min_us", 1300)
TILT_CENTER = TILT.get("center_us", 1725)
TILT_MAX = TILT.get("max_us", 2250)

# smoothing params (faster): smaller step + short sleep
STEP_US = 50         # microseconds per increment (smaller = smoother)
STEP_DELAY = 0.035   # seconds between increments (smaller = faster)

def ramp(pca, ch, start_us, target_us):
    if start_us == target_us:
        return True
    sign = 1 if target_us > start_us else -1
    cur = start_us
    tries = 0
    while (cur != target_us) and tries < 200:
        cur = cur + sign * min(abs(target_us - cur), STEP_US)
        try:
            pca.set_servo_us(ch, int(cur))
        except OSError as e:
            print("I/O err during ramp:", e)
            time.sleep(0.2)
            tries += 1
            continue
        time.sleep(STEP_DELAY)
    return True

def run_sweep():
    pca = create_pca()
    # start at centers
    try:
        pca.set_servo_us(PAN_CH, PAN_CENTER)
        pca.set_servo_us(TILT_CH, TILT_CENTER)
        time.sleep(0.6)
    except Exception as e:
        print("WARN init write:", e)
    # PAN sweep (min->center->max->center)
    ramp(pca, PAN_CH, PAN_CENTER, PAN_MIN)
    ramp(pca, PAN_CH, PAN_MIN, PAN_CENTER)
    ramp(pca, PAN_CH, PAN_CENTER, PAN_MAX)
    ramp(pca, PAN_CH, PAN_MAX, PAN_CENTER)
    # TILT sweep with conservative min
    ramp(pca, TILT_CH, TILT_CENTER, TILT_MIN)
    ramp(pca, TILT_CH, TILT_MIN, TILT_CENTER)
    ramp(pca, TILT_CH, TILT_CENTER, TILT_MAX)
    ramp(pca, TILT_CH, TILT_MAX, TILT_CENTER)
    print("Sweep done")

if __name__ == "__main__":
    run_sweep()
