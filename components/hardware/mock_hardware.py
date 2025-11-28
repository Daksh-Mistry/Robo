"""
components/hardware/mock_hardware.py
Convenience mocks used for local Windows testing.
"""
import time, random

class MockServo:
    def __init__(self, channel):
        self.channel = channel
        self.us = 1500
    def set_us(self, us):
        print(f"[MOCK Servo] ch{self.channel} -> {us}us")
        self.us = us

class MockMotor:
    def __init__(self,name):
        self.name = name
    def drive(self, speed):
        print(f"[MOCK Motor] {self.name} drive {speed}")

class MockRelay:
    def __init__(self,pin):
        self.pin = pin
    def on(self):
        print(f"[MOCK Relay] pin {self.pin} ON")
    def off(self):
        print(f"[MOCK Relay] pin {self.pin} OFF")
