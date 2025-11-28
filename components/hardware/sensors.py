"""
components/hardware/sensors.py
Portable sensor wrappers. Uses real GPIO on Linux (RPi) if available; else mocks.
Provides:
  - FlameSensor(pin), IRSensor(pin), UltrasonicSensor(trig, echo)
  - each has read() and self_test()
"""
import platform, time, random

USE_RPI = False
if platform.system().lower() == "linux":
    try:
        import RPi.GPIO as GPIO
        USE_RPI = True
    except Exception:
        USE_RPI = False

class SensorUnavailable(Exception):
    pass

class FlameSensor:
    def __init__(self, pin, name=None):
        self.pin = pin
        self.name = name or f"flame_{pin}"
        if USE_RPI:
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)

    def read(self):
        if USE_RPI:
            return GPIO.input(self.pin)
        return random.choice([0,0,0,1])  # mock behavior

    def self_test(self):
        vals = [self.read() for _ in range(10)]
        return {"min":min(vals), "max":max(vals), "samples":vals}

class IRSensor:
    def __init__(self, pin, name=None):
        self.pin = pin
        self.name = name or f"ir_{pin}"
        if USE_RPI:
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(pin, GPIO.IN)

    def read(self):
        if USE_RPI:
            return GPIO.input(self.pin)
        return random.choice([0,1,0,0])

    def self_test(self):
        vals = [self.read() for _ in range(10)]
        return {"min":min(vals), "max":max(vals), "samples":vals}

class UltrasonicSensor:
    def __init__(self, trig_pin, echo_pin, name=None):
        self.trig = trig_pin
        self.echo = echo_pin
        self.name = name or f"ultra_{trig_pin}_{echo_pin}"
        if USE_RPI:
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.trig, GPIO.OUT)
            GPIO.setup(self.echo, GPIO.IN)

    def read_distance(self):
        if not USE_RPI:
            # mock: random 0.5m - 3.0m or None occasionally
            if random.random() < 0.2:
                return None
            return round(random.uniform(0.5, 3.0), 2)
        # real implementation (kept simple)
        GPIO.output(self.trig, False)
        time.sleep(0.05)
        GPIO.output(self.trig, True)
        time.sleep(0.00001)
        GPIO.output(self.trig, False)
        t_start = time.time()
        timeout = t_start + 0.5
        while GPIO.input(self.echo) == 0 and time.time() < timeout:
            pass
        if time.time() >= timeout:
            return None
        t1 = time.time()
        while GPIO.input(self.echo) == 1 and time.time() < timeout:
            pass
        t2 = time.time()
        duration = t2 - t1
        distance_m = (duration * 34300) / 2 / 100
        return round(distance_m, 2)

    def self_test(self):
        vals = [self.read_distance() for _ in range(5)]
        return {"samples": vals}
