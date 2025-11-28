"""
tests/test_sensor_flame.py
Quick test to run flame sensor self_test using components.
"""
import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "components"))
from hardware.sensors import FlameSensor

def main():
    pins = [5,6,12,16,20]
    for p in pins:
        s = FlameSensor(p)
        print(f"Flame pin {p} test:", s.self_test())

if __name__ == "__main__":
    main()
