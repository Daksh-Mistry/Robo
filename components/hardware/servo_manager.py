# components/hardware/servo_manager.py
"""
Servo manager: safe, non-blocking servo control with smoothing, clamping and quick-stop.
"""

import threading
import time
import yaml
import os

# try to import project's PCA wrapper
from components.hardware.pca9685 import create_pca

# defaults (will be overridden by config.yaml if present)
DEFAULTS = {
    "pan_channel": 1,
    "tilt_channel": 0,
    "pan_min_us": 580,
    "pan_center_us": 1790,
    "pan_max_us": 3000,    # keep pan range unchanged
    "tilt_min_us": 1100,   # extended tilt range per request
    "tilt_center_us": 1725,
    "tilt_max_us": 2500,
    "step_us": 20,         # even smaller step for very smooth moves
    "step_delay": 0.015    # even shorter delay for smoother interpolation
}

_CFG_PATHS = [
    os.path.join(os.getcwd(), "config.yaml"),
    os.path.join(os.path.dirname(__file__), "..", "..", "config.yaml")
]

def _load_config():
    cfg = DEFAULTS.copy()
    for p in _CFG_PATHS:
        if os.path.exists(p):
            try:
                with open(p, "r") as f:
                    data = yaml.safe_load(f) or {}
                # Merge safely
                for k in cfg:
                    if k in data:
                        cfg[k] = data[k]
                break
            except Exception:
                pass
    return cfg

class ServoManager:
    def __init__(self):
        self.cfg = _load_config()
        self.pca = create_pca()
        self.lock = threading.Lock()
        self._pan_us = self.cfg["pan_center_us"]
        self._tilt_us = self.cfg["tilt_center_us"]
        self._move_thread = None
        self._stop_event = threading.Event()

        # apply initial center (best-effort)
        try:
            self._apply_us(self.cfg["pan_channel"], self._pan_us)
            self._apply_us(self.cfg["tilt_channel"], self._tilt_us)
        except Exception:
            # ignore hardware init errors here
            pass

    def _clamp(self, ch, us):
        if ch == self.cfg["pan_channel"]:
            return max(self.cfg["pan_min_us"], min(self.cfg["pan_max_us"], int(us)))
        else:
            return max(self.cfg["tilt_min_us"], min(self.cfg["tilt_max_us"], int(us)))

    def _apply_us(self, ch, us):
        """Low-level apply: always called under lock."""
        us = int(us)
        # wrapper API - use whatever your pca exposes: set_servo_us is expected
        if hasattr(self.pca, "set_servo_us"):
            self.pca.set_servo_us(ch, us)
        elif hasattr(self.pca, "set_servo_angle"):
            # fallback: estimate angle (0-180)
            ch_min = self.cfg["pan_min_us"] if ch == self.cfg["pan_channel"] else self.cfg["tilt_min_us"]
            ch_max = self.cfg["pan_max_us"] if ch == self.cfg["pan_channel"] else self.cfg["tilt_max_us"]
            ratio = (us - ch_min) / float(ch_max - ch_min)
            angle = max(0, min(180, int(ratio * 180)))
            self.pca.set_servo_angle(ch, angle)
        else:
            raise RuntimeError("PCA interface doesn't expose set_servo_us or set_servo_angle")

    def _run_move(self, target_pan, target_tilt, step_us, delay_s):
        self._stop_event.clear()
        pan = self._pan_us
        tilt = self._tilt_us

        # step until both reach target or stopped
        while not self._stop_event.is_set():
            done = True
            # pan step
            if abs(pan - target_pan) > 0:
                done = False
                diff = target_pan - pan
                step = step_us if abs(diff) > step_us else abs(diff)
                pan += step if diff > 0 else -step

            # tilt step
            if abs(tilt - target_tilt) > 0:
                done = False
                diff = target_tilt - tilt
                step = step_us if abs(diff) > step_us else abs(diff)
                tilt += step if diff > 0 else -step

            # clamp
            pan = self._clamp(self.cfg["pan_channel"], pan)
            tilt = self._clamp(self.cfg["tilt_channel"], tilt)

            # write
            try:
                with self.lock:
                    self._apply_us(self.cfg["pan_channel"], int(pan))
                    self._apply_us(self.cfg["tilt_channel"], int(tilt))
                self._pan_us = int(pan)
                self._tilt_us = int(tilt)
            except OSError as e:
                # I/O may fail under power sag: back off and retry
                time.sleep(0.25)
            except Exception:
                pass

            if done:
                break
            time.sleep(delay_s)
    
    def move_to_us(self, pan_us=None, tilt_us=None, wait=False, step_us=None, delay_s=None):
        """Start moving servos toward pan_us/tilt_us. Non-blocking unless wait=True."""
        target_pan = self._pan_us if pan_us is None else self._clamp(self.cfg["pan_channel"], pan_us)
        target_tilt = self._tilt_us if tilt_us is None else self._clamp(self.cfg["tilt_channel"], tilt_us)
        step_us = step_us or self.cfg["step_us"]
        delay_s = delay_s or self.cfg["step_delay"]

        # stop current move
        self.stop_move()

        # start thread
        self._move_thread = threading.Thread(
            target=self._run_move, args=(target_pan, target_tilt, step_us, delay_s), daemon=True
        )
        self._move_thread.start()
        if wait:
            self._move_thread.join()

    def move_relative(self, pan_delta_us=0, tilt_delta_us=0, wait=False):
        return self.move_to_us(self._pan_us + pan_delta_us, self._tilt_us + tilt_delta_us, wait=wait)

    def stop_move(self):
        self._stop_event.set()
        if self._move_thread and self._move_thread.is_alive():
            self._move_thread.join(timeout=1.0)
        self._move_thread = None
        self._stop_event.clear()

    def set_direct_us(self, ch, us):
        """Single-shot direct write (clamped)."""
        us = self._clamp(ch, us)
        with self.lock:
            self._apply_us(ch, us)
        if ch == self.cfg["pan_channel"]:
            self._pan_us = us
        else:
            self._tilt_us = us

    def get_positions_us(self):
        return {"pan_us": int(self._pan_us), "tilt_us": int(self._tilt_us)}

# singleton helper
_manager = None

def init_servo_manager():
    global _manager
    if _manager is None:
        _manager = ServoManager()
    return _manager

def get_servo_manager():
    return init_servo_manager()