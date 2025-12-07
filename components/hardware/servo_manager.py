# components/hardware/servo_manager.py
"""
High-level servo manager.
Provides smooth moves, clamping and channel mapping.

PAN = channel 1 (horizontal)
TILT = channel 0 (vertical)

Pulse ranges provided per-user:
TILT_MIN_US = 1200
TILT_MAX_US = 2250
PAN_MIN_US  = 580
PAN_MAX_US  = 3000

Direction:
PAN_INCREASE = left (increasing angle moves left)
TILT_INCREASE = up (increasing angle moves up)
"""
import time, threading

from components.hardware import pca9685

# mapping & calibration (use your validated numbers)
PAN_CHANNEL = 1
TILT_CHANNEL = 0

# user-provided pulses (microseconds)
TILT_MIN_US = 1200
TILT_MAX_US = 2250
PAN_MIN_US  = 580
PAN_MAX_US  = 3000

# polarity: set multiplier to 1 or -1 to invert behavior
PAN_POLARITY = 1   # 1 = increasing angle -> left (as you specified)
TILT_POLARITY = 1  # 1 = increasing angle -> up (default)

# smoothing params
DEFAULT_STEPS = 12
STEP_DELAY = 0.02  # seconds between intermediate steps

# internal state
_state = {
    "pan_angle": 90.0,
    "tilt_angle": 90.0,
    "lock": threading.Lock()
}

# init hardware
pca9685.init()

def _angle_to_pulse(channel_name: str, angle: float) -> int:
    if channel_name == "pan":
        # normalize angle into 0..180 then apply polarity
        ang = max(0.0, min(180.0, float(angle)))
        if PAN_POLARITY < 0:
            ang = 180.0 - ang
        return int(PAN_MIN_US + (PAN_MAX_US - PAN_MIN_US) * (ang / 180.0))
    else:
        ang = max(0.0, min(180.0, float(angle)))
        if TILT_POLARITY < 0:
            ang = 180.0 - ang
        return int(TILT_MIN_US + (TILT_MAX_US - TILT_MIN_US) * (ang / 180.0))

def set_pan(angle: float, smooth: bool = True, steps: int = DEFAULT_STEPS):
    with _state["lock"]:
        target = max(0.0, min(180.0, float(angle)))
        start = _state["pan_angle"]
        _state["pan_angle"] = target
    if not smooth or steps <= 1:
        pulse = _angle_to_pulse("pan", target)
        pca9685.set_servo_pulse_us(PAN_CHANNEL, pulse)
        return
    # smooth interpolation
    for i in range(1, steps+1):
        t = start + (target - start) * (i / steps)
        pca9685.set_servo_pulse_us(PAN_CHANNEL, _angle_to_pulse("pan", t))
        time.sleep(STEP_DELAY)

def set_tilt(angle: float, smooth: bool = True, steps: int = DEFAULT_STEPS):
    with _state["lock"]:
        target = max(0.0, min(180.0, float(angle)))
        start = _state["tilt_angle"]
        _state["tilt_angle"] = target
    if not smooth or steps <= 1:
        pulse = _angle_to_pulse("tilt", target)
        pca9685.set_servo_pulse_us(TILT_CHANNEL, pulse)
        return
    for i in range(1, steps+1):
        t = start + (target - start) * (i / steps)
        pca9685.set_servo_pulse_us(TILT_CHANNEL, _angle_to_pulse("tilt", t))
        time.sleep(STEP_DELAY)

def get_positions():
    return {"pan": _state["pan_angle"], "tilt": _state["tilt_angle"]}
