import time
from components.hardware.pca9685 import create_pca
import yaml, pathlib

p=pathlib.Path("config.yaml")
cfg = yaml.safe_load(p.read_text()) if p.exists() else {}
s = cfg.get("servos", {})
PAN_CH = s.get("pan",{}).get("channel",1)
TILT_CH= s.get("tilt",{}).get("channel",0)

PAN_MIN = s.get("pan",{}).get("min_us",700)
PAN_CENTER = s.get("pan",{}).get("center_us",1790)
PAN_MAX = s.get("pan",{}).get("max_us",2800)

TILT_MIN = s.get("tilt",{}).get("min_us",1300)
TILT_CENTER = s.get("tilt",{}).get("center_us",1725)
TILT_MAX = s.get("tilt",{}).get("max_us",2250)

# SAFER smoothing: tiny steps, longer delay
STEP_US = 25
STEP_DELAY = 0.05

def safe_write(pca, ch, us, tries=5):
    for attempt in range(1,tries+1):
        try:
            pca.set_servo_us(ch, int(us))
            return True
        except OSError as e:
            print("I/O err:", e, "retry", attempt)
            time.sleep(0.2 * attempt)
    return False

def ramp(pca, ch, start, target):
    cur = start
    sign = 1 if target>start else -1
    while cur != target:
        step = min(abs(target-cur), STEP_US)
        cur += sign * step
        if not safe_write(pca,ch,cur):
            # on persistent I/O failure, back off a little and stop this ramp
            print("Persistent I/O failure on ch",ch,"at",cur,"us -> abort ramp")
            return False
        time.sleep(STEP_DELAY)
    return True

def sweep():
    pca = create_pca()
    # center first
    safe_write(pca,PAN_CH,PAN_CENTER)
    safe_write(pca,TILT_CH,TILT_CENTER)
    time.sleep(0.6)
    # pan: center -> near-min -> center -> near-max -> center
    ramp(pca,PAN_CH,PAN_CENTER, PAN_MIN + 50)   # don't hit hard extreme
    time.sleep(0.4)
    ramp(pca,PAN_CH,PAN_MIN + 50, PAN_CENTER)
    time.sleep(0.2)
    ramp(pca,PAN_CH,PAN_CENTER, PAN_MAX - 50)
    time.sleep(0.4)
    ramp(pca,PAN_CH,PAN_MAX - 50, PAN_CENTER)
    # tilt: conservative sweep
    ramp(pca,TILT_CH,TILT_CENTER, TILT_MIN + 50)
    time.sleep(0.3)
    ramp(pca,TILT_CH,TILT_MIN + 50, TILT_CENTER)
    ramp(pca,TILT_CH,TILT_CENTER, TILT_MAX - 50)
    time.sleep(0.3)
    ramp(pca,TILT_CH,TILT_MAX - 50, TILT_CENTER)
    print("SAFE sweep complete")

if __name__=="__main__":
    sweep()
