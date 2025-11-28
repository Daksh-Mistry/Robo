"""
tests/test_sensor_ir.py
Quick IR sensor test (mock if on Windows).
"""
import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "components"))
from hardware.sensors import IRSensor

def main():
    pins = [10,9]
    for p in pins:
        s = IRSensor(p)
        print(f"IR pin {p} samples:", [s.read() for _ in range(6)])

if __name__ == "__main__":
    main()
