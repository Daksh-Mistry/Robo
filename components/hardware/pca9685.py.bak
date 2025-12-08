# components/hardware/pca9685.py
"""
PCA9685 servo driver helper (minimal, safe).
Exposes: set_servo_pulse_us(channel, pulse_us) and set_servo_angle(channel, angle, min_us, max_us)
Assumes frequency 50Hz (20ms period). 12-bit resolution (4096).
"""
import time
try:
    import board
    import busio
    from adafruit_pca9685 import PCA9685
except Exception:
    # When running on Windows or without hardware, keep a light fallback
    board = None
    PCA9685 = None

FREQUENCY = 50  # Hz
_PERIOD_US = 1_000_000 // FREQUENCY  # 20,000 us

_i2c = None
_pca = None

def init(create_if_missing=True):
    global _i2c, _pca
    if _pca is not None:
        return _pca
    try:
        import busio, board
        _i2c = busio.I2C(board.SCL, board.SDA)
        _pca = PCA9685(_i2c)
        _pca.frequency = FREQUENCY
        return _pca
    except Exception:
        _pca = None
        return None

def _pulse_us_to_duty(pulse_us: int) -> int:
    """
    Convert pulse width in microseconds to 12-bit duty cycle value for PCA9685.
    """
    # duty = pulse_us / period_us * 4096
    duty = int(pulse_us * 4096 / _PERIOD_US)
    if duty < 0: duty = 0
    if duty > 0xFFFF: duty = 0xFFFF
    return duty

def set_servo_pulse_us(channel: int, pulse_us: int):
    """
    Set raw servo pulse (microseconds) on given channel.
    Clamps to [0, period_us].
    """
    pulse_us = int(max(0, min(_PERIOD_US, pulse_us)))
    duty = _pulse_us_to_duty(pulse_us)
    if _pca is None:
        # no hardware: just log or ignore
        # print(f"[PCA MOCK] ch{channel} pulse {pulse_us}us duty {duty}")
        return
    try:
        # adafruit_pca9685 channels accept .duty_cycle (16-bit)
        _pca.channels[channel].duty_cycle = duty
    except Exception:
        # on errors, try re-init once
        init()
        if _pca:
            _pca.channels[channel].duty_cycle = duty

def set_servo_angle(channel: int, angle: float, min_us: int, max_us: int):
    """
    Map angle [0..180] to pulse_us between min_us..max_us and set it.
    """
    a = max(0.0, min(180.0, float(angle)))
    pulse = int(min_us + (max_us - min_us) * (a / 180.0))
    set_servo_pulse_us(channel, pulse)


# ------------------------------------------------------------------
# Backwards-compatible wrapper used by older tools/tests
# ------------------------------------------------------------------
class _PCAWrapper:
    def __init__(self):
        # Ensure hardware is initialised (may be None for mock)
        init()

    def set_servo_us(self, channel: int, us: int):
        """Set servo using microseconds (legacy API name)."""
        set_servo_pulse_us(channel, int(us))

    def set_servo_angle(self, channel: int, angle: float, min_us: int = 500, max_us: int = 2500):
        set_servo_angle(channel, angle, min_us, max_us)

    def deinit(self):
        global _pca
        try:
            if _pca is not None and hasattr(_pca, 'deinit'):
                _pca.deinit()
        except Exception:
            pass
        _pca = None


def create_pca():
    """Factory for PCA wrapper to preserve older API used in tools/tests."""
    return _PCAWrapper()
