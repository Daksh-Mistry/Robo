# components/ui/vision_capture.py
"""
Unified camera handler for rpicam (legacy PiCamera):
- Uses V4L2 with timeout to prevent hanging.
- Falls back to mock mode if initialization times out.
- Exposes start_capture(), read_frame(), stop_capture().
- read_frame() returns (ok:bool, bgr_frame:np.ndarray or None)
"""

import time
import logging
import numpy as np
import threading

logger = logging.getLogger("vision_capture")
logger.setLevel(logging.INFO)

USE_MOCK = False

# Configurable defaults
DEVICE_PATH = "/dev/video0"
REQUEST_SIZE = (1280, 720)  # width, height
CAPTURE_FPS = 20

# Internal state
_cam = None
_mode = None  # "v4l2" or "mock"
_init_lock = threading.Lock()


def start_capture(width=1280, height=720):
    """
    Start camera: V4L2 with timeout for rpicam systems.
    Fallback to mock if V4L2 hangs or fails.
    Returns True on success (or mock fallback).
    """
    global _cam, _mode, USE_MOCK
    w = width or REQUEST_SIZE[0]
    h = height or REQUEST_SIZE[1]

    # V4L2 on rpicam can hang; use thread with timeout
    cap_holder = {'cap': None, 'ok': False}
    
    def try_open_v4l2():
        try:
            import cv2
            cap = cv2.VideoCapture(DEVICE_PATH, cv2.CAP_V4L2)
            # Set non-blocking/small buffer properties
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if cap.isOpened():
                cap_holder['cap'] = cap
                cap_holder['ok'] = True
                logger.info("V4L2 opened successfully")
            else:
                logger.warning("V4L2 opened but isOpened() returned False")
                cap.release()
                cap_holder['ok'] = False
        except Exception as e:
            logger.warning(f"V4L2 open exception: {e}")
            cap_holder['ok'] = False
    
    thread = threading.Thread(target=try_open_v4l2, daemon=True)
    thread.start()
    thread.join(timeout=2.0)  # Wait max 2 seconds
    
    if cap_holder['ok'] and cap_holder['cap'] is not None:
        _cam = cap_holder['cap']
        _mode = "v4l2"
        logger.info("Camera: started V4L2 %s (%dx%d)", DEVICE_PATH, w, h)
        return True
    
    # Fallback to mock mode (non-blocking)
    logger.warning("Camera: V4L2 init timeout or failed, using mock mode")
    _cam = None
    _mode = "mock"
    USE_MOCK = True
    return True  # Mock is still valid


def read_frame(timeout=None):
    """
    Returns: (ok:bool, frame_bgr:ndarray|None)
    Always returns BGR or synthetic frame in mock mode.
    """
    global _cam, _mode
    
    if _mode == "v4l2" and _cam is not None:
        try:
            ok, frame = _cam.read()
            if not ok or frame is None:
                return False, None
            # rotate 180 degrees to fix upside-down camera
            import cv2
            frame = cv2.rotate(frame, cv2.ROTATE_180)
            return True, frame
        except Exception as e:
            logger.exception("V4L2 read failed: %s", e)
            return False, None
    
    # Mock mode: return synthetic frame
    if _mode == "mock":
        try:
            import cv2
            # Create a simple gradient frame
            frame = np.zeros((720, 1280, 3), dtype=np.uint8)
            cv2.putText(frame, "Mock Camera (V4L2 timeout)", (200, 360), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 2)
            return True, frame
        except Exception as e:
            logger.exception("Mock frame generation failed: %s", e)
            return False, None

    return False, None


def stop_capture():
    global _cam, _mode
    try:
        if _mode == "v4l2" and _cam is not None:
            try:
                _cam.release()
            except Exception:
                pass
    finally:
        _cam = None
        _mode = None


def is_mock():
    return _mode == "mock"


# self-test
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ok = start_capture()
    print("started:", ok, "mode:", _mode)
    for i in range(5):
        ok, f = read_frame()
        print("frame", i, "ok:", ok, "shape:", None if f is None else f.shape)
        time.sleep(0.2)
    stop_capture()
