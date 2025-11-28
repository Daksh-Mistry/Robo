"""
tests/test_pca_calibration.py
Simple PCA write test (mock on Windows).
"""
import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "components"))
from hardware.pca9685 import create_pca

def main():
    p = create_pca()
    print("PCA created:", p)
    try:
        p.set_servo_us(0, 1500)
        p.set_servo_us(1, 1500)
    except Exception as e:
        print("Write test failed:", e)
    p.deinit()

if __name__ == "__main__":
    main()
