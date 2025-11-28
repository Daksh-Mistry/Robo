"""
mock_hardware.py
Windows-only simulation of full robot hardware:
- sensors (flame, IR, ultrasonic)
- servos (pan, tilt)
- motors (left/right)
- relay/pump
Emits events to UI via socketio.
"""

import random
import time

from components.ui.socketio_server import (
    send_sensor_update,
    send_servo_update,
    send_log
)

class MockHardware:
    def __init__(self):
        # simulated servo angles
        self.pan = 90
        self.tilt = 90

        # simulated motor speeds
        self.left_speed = 0
        self.right_speed = 0

        # pump
        self.pump_on = False

        # sensors
        self.sensors = {
            "flame_array": [0, 0, 0, 0, 0],
            "flame_front": 0,
            "flame_back": 0,
            "ir_front": 0,
            "ir_back": 0,
            "ultrasonic": 1.5  # meters
        }

    # ------------------------------------------------------------
    # SIMULATED ACTUATORS
    # ------------------------------------------------------------
    def set_pan(self, angle):
        self.pan = max(0, min(180, angle))
        send_servo_update({"pan": self.pan})

    def set_tilt(self, angle):
        self.tilt = max(0, min(180, angle))
        send_servo_update({"tilt": self.tilt})

    def set_motors(self, left, right):
        self.left_speed = left
        self.right_speed = right
        send_log(f"[MOTOR] L={left} R={right}")

    def pump(self, on):
        self.pump_on = bool(on)
        send_log(f"[PUMP] {'ON' if on else 'OFF'}")

    # ------------------------------------------------------------
    # SIMULATED SENSORS
    # ------------------------------------------------------------
    def update_sensors(self):
        # flame array random spikes
        self.sensors["flame_array"] = [
            random.choice([0, 0, 0, 1]) for _ in range(5)
        ]

        # single flames (front/back)
        self.sensors["flame_front"] = random.choice([0, 0, 1])
        self.sensors["flame_back"] = random.choice([0, 0, 1])

        # IR
        self.sensors["ir_front"] = random.choice([0, 0, 1])
        self.sensors["ir_back"] = random.choice([0, 0, 1])

        # ultrasonic (simulate something 1.0–2.0 meters away)
        self.sensors["ultrasonic"] = round(random.uniform(0.8, 2.5), 2)

        # send to UI
        send_sensor_update(self.sensors)

        return self.sensors

# global instance
mock = MockHardware()
