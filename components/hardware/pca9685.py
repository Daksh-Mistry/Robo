"""
PCA9685 compatibility wrapper for project.
Provides:
 - create_pca() -> object with:
    - set_servo_us(channel, microseconds)
    - set_servo_angle(channel, degrees)
    - deinit()
    - (light compatibility) channels -> NOT supported for direct duty writes
Uses adafruit_servokit.ServoKit under the hood (gracefully degrades to mock if unavailable).
"""
from time import sleep
try:
    from adafruit_servokit import ServoKit
    _SERVOKIT_AVAILABLE = True
except Exception as e:
    _SERVOKIT_AVAILABLE = False

class _PCAWrapper:
    def __init__(self, channels=16, frequency=50):
        self._kit = None
        self._channels = channels
        self.frequency = frequency
        # servo pulse limits store (optional)
        self._pw_range = {i: (500, 2500) for i in range(channels)}
        
        # Try to initialize ServoKit if available
        if _SERVOKIT_AVAILABLE:
            try:
                self._kit = ServoKit(channels=channels, frequency=frequency)
            except Exception:
                self._kit = None

    def set_servo_us(self, channel:int, microseconds:int):
        """Set servo by pulse width in microseconds (safe)."""
        if channel < 0 or channel >= self._channels:
            raise ValueError("channel out of range")
        # Convert microseconds -> angle (0-180) using stored range
        mn, mx = self._pw_range.get(channel, (500, 2500))
        # clamp
        us = max(mn, min(mx, int(microseconds)))
        # map us->angle
        angle = 0 if mx==mn else int((us - mn) * 180.0 / (mx - mn))
        # send via kit (if available)
        if self._kit:
            try:
                self._kit.servo[channel].angle = angle
            except Exception:
                pass  # gracefully ignore hardware errors

    def set_servo_angle(self, channel:int, angle:int):
        """Set by angle (0-180)."""
        if channel < 0 or channel >= self._channels:
            raise ValueError("channel out of range")
        angle = int(max(0, min(180, angle)))
        if self._kit:
            try:
                self._kit.servo[channel].angle = angle
            except Exception:
                pass  # gracefully ignore hardware errors

    def set_pulse_width_range(self, channel:int, minimum_us:int, maximum_us:int):
        """Expose same API as ServoKit to set custom pulse range per channel."""
        self._pw_range[channel] = (int(minimum_us), int(maximum_us))
        if self._kit:
            try:
                # also set on the underlying kit object if available
                self._kit.servo[channel].set_pulse_width_range(int(minimum_us), int(maximum_us))
            except Exception:
                pass

    def deinit(self):
        # nothing special to do for ServoKit; just sleep a bit
        try:
            sleep(0.01)
        except Exception:
            pass

    # Provide friendly error if old code tries to access channels object
    @property
    def channels(self):
        raise AttributeError("Direct 'channels' access is not supported. Use set_servo_us/set_servo_angle or set_pulse_width_range()")

def create_pca(channels=16, frequency=50):
    return _PCAWrapper(channels=channels, frequency=frequency)
