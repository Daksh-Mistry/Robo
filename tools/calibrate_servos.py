"""
tools/calibrate_servos.py
Interactive (console) servo calibration that works with mocks on Windows.
Writes recommended min/center/max to config.yaml (prints only on Windows).
"""
import yaml, os, sys, time
from components.hardware.pca9685 import create_pca

CONFIG_PATH = os.path.join(os.getcwd(), "config.yaml")

def prompt_int(prompt, default):
    v = input(f"{prompt} [{default}]: ").strip()
    return int(v) if v else default

def main():
    print("Servo calibration helper (safe). Press Ctrl+C to exit.")
    pca = create_pca()
    pan_ch = int(input("Pan channel (default 0): ") or 0)
    tilt_ch = int(input("Tilt channel (default 1): ") or 1)
    print("You will be asked to confirm three positions for each servo.")
    for name, ch in [("PAN", pan_ch), ("TILT", tilt_ch)]:
        print(f"\nCalibrating {name} on channel {ch}.")
        min_us = prompt_int("Enter min microseconds (safe default 500)", 500)
        center_us = prompt_int("Enter center microseconds (safe default 1500)", 1500)
        max_us = prompt_int("Enter max microseconds (safe default 2500)", 2500)
        print(f"Applying center {center_us}us for 1s")
        try:
            pca.set_servo_us(ch, center_us)
        except Exception as e:
            print("Warning: cannot write to PCA (mock or missing libs).", e)
        time.sleep(1)
        # write to config (print only on non-Pi)
        if os.path.exists(CONFIG_PATH):
            cfg = yaml.safe_load(open(CONFIG_PATH)) or {}
        else:
            cfg = {}
        cfg.setdefault("hardware", {}).setdefault("servo", {})
        cfg["hardware"]["servo"].setdefault(name.lower(), {})
        cfg["hardware"]["servo"][name.lower()].update({"min_us": min_us, "center_us": center_us, "max_us": max_us})
        with open(CONFIG_PATH, "w") as f:
            yaml.safe_dump(cfg, f)
        print(f"Saved {name} calibration to {CONFIG_PATH}")

if __name__ == "__main__":
    main()
