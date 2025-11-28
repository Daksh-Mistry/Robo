"""
components/hardware/pca9685.py
Portable PCA9685 wrapper: uses real Adafruit driver on Linux (Pi) if available,
falls back to MockPCA when not available (Windows dev).
API:
  - detect() -> bool
  - set_servo_us(channel, us)
  - deinit()
"""
import sys, platform, time

# If running on Linux and adafruit libs exist we'll use them; else use mock
USE_REAL = False
if platform.system().lower() == "linux":
    try:
        import board, busio
        from adafruit_pca9685 import PCA9685
        USE_REAL = True
    except Exception:
        USE_REAL = False

class MockPCA:
    def __init__(self, addr=0x40):
        self.addr = addr
        self._channels = [0]*16
        self.frequency = 50
        print("[MOCK PCA] initialized at 0x%02x" % self.addr)
    def detect(self):
        return True
    def set_servo_us(self, channel, us):
        self._channels[channel] = us
        print(f"[MOCK PCA] ch{channel} -> {us}us")
    def deinit(self):
        print("[MOCK PCA] deinit")

if USE_REAL:
    class PCAWrapper:
        def __init__(self, i2c_bus=1, addr=0x40, freq=50):
            i2c = busio.I2C(board.SCL, board.SDA)
            self.pca = PCA9685(i2c, address=addr)
            self.pca.frequency = freq
            self.addr = addr
        def detect(self):
            return True
        def set_servo_us(self, channel, us):
            # convert microseconds to 16bit duty
            period_us = 1_000_000.0 / self.pca.frequency
            duty = int(max(0, min(0xFFFF, (us/period_us) * 0xFFFF)))
            self.pca.channels[channel].duty_cycle = duty
        def deinit(self):
            self.pca.deinit()
else:
    class PCAWrapper(MockPCA):
        def __init__(self, addr=0x40, freq=50):
            super().__init__(addr)
            self.frequency = freq

# factory
def create_pca(addr=0x40, freq=50):
    return PCAWrapper(addr=addr, freq=freq)
