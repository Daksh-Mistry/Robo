"""
tests/test_sensor_ultrasonic.py
Runs ultrasonic self_test (mocked on Windows).
"""
import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), "components"))
from hardware.sensors import UltrasonicSensor

def main():
    us = UltrasonicSensor(4,25)
    print("Ultrasonic samples:", us.self_test())

if __name__ == "__main__":
    main()
