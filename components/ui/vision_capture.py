"""
vision_capture.py
Laptop-first webcam capture module.
- Works on Windows (OpenCV)
- Falls back to mock frames if no camera
- Pi-ready (detects /dev/video0 later)
"""

import cv2


import yaml
import os
from components.ai.detection_mocker import get_detections
import time
import platform
import threading
import numpy as np

# ---------- dynamic config helpers (reads config.yaml) ----------
import yaml, os, time
_CONFIG_PATH = os.path.join(os.getcwd(), "config.yaml")
_config_last_load = 0
_config_cache = {}

def _load_config(force=False, ttl=1.0):
    """Read config.yaml with a small TTL cache (seconds)."""
    global _config_last_load, _config_cache
    now = time.time()
    if not force and (now - _config_last_load) < ttl and _config_cache:
        return _config_cache
    try:
        with open(_CONFIG_PATH, "r") as f:
            cfg = yaml.safe_load(f) or {}
    except Exception:
        cfg = {}
    _config_cache = cfg
    _config_last_load = now
    return cfg

# load dev config toggles
CONFIG_PATH = os.path.join(os.getcwd(), 'config.yaml')
try:
    cfg = yaml.safe_load(open(CONFIG_PATH)) or {}
except Exception:
    cfg = {}
DEV_CFG = cfg.get('dev', {})
ENABLE_OVERLAY = DEV_CFG.get('enable_overlay', True)
USE_DETECTION_MOCKER = DEV_CFG.get('use_detection_mocker', True)
class VisionCapture:
    def __init__(self, width=640, height=480, fps=15):
        self.width = width
        self.height = height
        self.fps = fps
        self.capture = None
        self.last_frame = None
        self.running = False
        self.mock_mode = False

        if platform.system().lower() == "windows":
            self.device_index = 0   # Laptop webcam
        else:
            self.device_index = "/dev/video0"

        # Try to open camera
        try:
            self.capture = cv2.VideoCapture(self.device_index)
            if not self.capture.isOpened():
                print("[vision] No webcam detected, switching to mock frames.")
                self.mock_mode = True
        except Exception:
            print("[vision] Error opening camera, switching to mock frames.")
            self.mock_mode = True

    def _mock_loop(self):
        """Generate moving colored mock frames."""
        t = 0
        while self.running:
            frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
            cv2.putText(frame, f"MOCK FRAME t={t}", (30, 80),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0,255,0), 2)
            self.last_frame = frame
            t += 1
            time.sleep(1 / self.fps)

    def _capture_loop(self):
        """Capture real webcam frames."""
        while self.running:
            ret, frame = self.capture.read()
            if not ret:
                print("[vision] camera read failed; switching to mock.")
                self.mock_mode = True
                break
            frame = cv2.resize(frame, (self.width, self.height))
            self.last_frame = frame
            time.sleep(1 / self.fps)

        # fallback mock mode
        if self.mock_mode:
            self._mock_loop()

    def start(self):
        if self.running:
            return
        self.running = True
        th = threading.Thread(target=self._mock_loop if self.mock_mode else self._capture_loop,
                              daemon=True)
        th.start()
        print("[vision] capture started. mock=", self.mock_mode)

    def stop(self):
        self.running = False
        if self.capture:
            self.capture.release()
        print("[vision] capture stopped.")

    def get_frame(self):
        """Return JPEG bytes."""
        if self.last_frame is None:
            # Return a placeholder frame
            frame = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        else:
            frame = self.last_frame.copy()
        # --- dynamic detection + overlay (dev-config controlled) ---
        cfg = _load_config()
        dev_cfg = cfg.get("dev", {})

        # choose detector (mocker or local model)
        use_mocker = bool(dev_cfg.get("use_detection_mocker", USE_DETECTION_MOCKER))
        if use_mocker:
            try:
                # detection_mocker exports get_detections(frame)
                from components.ai.detection_mocker import get_detections as _get_detections_fn
                detections = _get_detections_fn(frame)
            except Exception:
                detections = []
        else:
            try:
                detections = detect_frame(frame)  # implement elsewhere if needed
            except Exception:
                detections = []

        # overlay drawing (minimal & safe)
        enable_overlay = bool(dev_cfg.get("enable_overlay", ENABLE_OVERLAY))
        if enable_overlay:
            try:
                for d in (detections or []):
                    try:
                        bbox = d.get("bbox")
                        label = d.get("label", "obj")
                        if bbox and len(bbox) >= 4:
                            x, y, w, h = bbox[:4]
                            try:
                                cv2.rectangle(frame, (int(x), int(y)), (int(x + w), int(y + h)), (0, 0, 255), 2)
                                cv2.putText(frame, f"{label} {d.get('confidence',0):.2f}", (int(x), int(y) - 6),
                                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                            except Exception:
                                pass
                    except Exception:
                        continue
            except Exception:
                pass

        ok, jpg = cv2.imencode('.jpg', frame)
        return jpg.tobytes()

# global instance
vision = VisionCapture()

def start_capture():
    vision.start()

def get_frame():
    return vision.get_frame()


def draw_detections(frame, detections):
    """Draw simple bbox + label on BGR frame (cv2 image)."""
    for d in (detections or []):
        try:
            x, y, w, h = d.get('bbox', [0, 0, 0, 0])
            conf = d.get('confidence', 0.0)
            label = f"{d.get('label','obj')} {conf:.2f}"
            x2 = int(x + w); y2 = int(y + h)
            cv2.rectangle(frame, (int(x), int(y)), (x2, y2), (0,128,255), 2)
            cv2.putText(frame, label, (int(x), max(10, int(y)-6)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255,255,255), 1)
        except Exception:
            continue

