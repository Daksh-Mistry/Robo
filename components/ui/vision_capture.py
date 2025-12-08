# components/vision/vision_capture.py
"""
Unified camera handler:
- Uses Picamera2 (libcamera) when available (preferred on Pi).
- Falls back to OpenCV V4L2 on /dev/video0.
- Exposes start_capture(), read_frame(), stop_capture().
- read_frame() returns (ok:bool, bgr_frame:np.ndarray or None)
"""

import time
import logging
import numpy as np

logger = logging.getLogger("vision_capture")
logger.setLevel(logging.INFO)

USE_MOCK = False

# Try Picamera2 first
try:
    from picamera2 import Picamera2, Preview
    from libcamera import Transform
    PICAMERA2_AVAILABLE = True
except Exception:
    PICAMERA2_AVAILABLE = False

# DO NOT import cv2 at module level — it blocks! Lazy-import inside functions.

# Configurable defaults
DEVICE_PATH = "/dev/video0"
REQUEST_SIZE = (1280, 720)  # width, height
CAPTURE_FPS = 20

# Internal state
_cam = None
_mode = None  # "picamera2", "v4l2", or "mock"
_init_lock = __import__('threading').Lock()
_init_started = False

def start_capture(width=1280, height=720):
    """
    Start camera: force Picamera2 if available, fall back to V4L2.
    Returns True on success (or mock fallback), False on fatal failure.
    """
    global _cam, _mode
    w = width or REQUEST_SIZE[0]
    h = height or REQUEST_SIZE[1]

    try:
        # Try Picamera2 first (preferred)
        from picamera2 import Picamera2
        import cv2
        picam = Picamera2()
        cfg = picam.create_preview_configuration(main={"size": (w, h)})
        picam.configure(cfg)
        picam.start()
        _cam = picam
        _mode = "picamera2"
        logger.info("Camera: started Picamera2 %dx%d", w, h)
        return True
    except Exception as e:
        logger.warning("Picamera2 init failed, trying V4L2: %s", e)

    try:
        import cv2
        cap = cv2.VideoCapture(DEVICE_PATH, cv2.CAP_V4L2)
        if not cap.isOpened():
            logger.warning("V4L2 capture open failed.")
            try:
                cap.release()
            except Exception:
                pass
            _cam = None
            _mode = None
            return False
        _cam = cap
        _mode = "v4l2"
        logger.info("Camera: started V4L2 %s (%dx%d)", DEVICE_PATH, w, h)
        return True
    except Exception as e:
        logger.exception("V4L2 init failed: %s", e)
        _cam = None
        _mode = None
        return False
def read_frame(timeout=None):
    """
    Returns: (ok:bool, frame_bgr:ndarray|None)
    - Always returns BGR (cv2 standard).
    - If Picamera2 returns 4 channels we convert RGBA->BGR.
    - We rotate 180 degrees to correct upside-down sensor.
    """
    global _cam, _mode
    import cv2, time
    if _mode == "picamera2" and _cam is not None:
        try:
            # Picamera2.capture_array() may block; use simple call
            arr = _cam.capture_array()
            if arr is None:
                return False, None
            # Picamera2 often returns RGBA/XBGR => convert to BGR
            if len(arr.shape) == 3 and arr.shape[2] == 4:
                frame = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
            elif len(arr.shape) == 3 and arr.shape[2] == 3:
                frame = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
            else:
                frame = arr
            # rotate 180 degrees to fix upside-down camera
            frame = cv2.rotate(frame, cv2.ROTATE_180)
            return True, frame
        except TypeError:
            # older picamera2 versions may not accept timeout param; try again simple
            try:
                arr = _cam.capture_array()
                if arr is None:
                    return False, None
                if len(arr.shape) == 3 and arr.shape[2] == 4:
                    frame = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
                elif len(arr.shape) == 3 and arr.shape[2] == 3:
                    frame = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
                else:
                    frame = arr
                frame = cv2.rotate(frame, cv2.ROTATE_180)
                return True, frame
            except Exception as e:
                logger.exception("Picamera2 read failed: %s", e)
                return False, None
        except Exception as e:
            logger.exception("Picamera2 read failed: %s", e)
            return False, None

    if _mode == "v4l2" and _cam is not None:
        try:
            ok, frame = _cam.read()
            if not ok or frame is None:
                return False, None
            # rotate if needed
            frame = cv2.rotate(frame, cv2.ROTATE_180)
            return True, frame
        except Exception as e:
            logger.exception("V4L2 read failed: %s", e)
            return False, None

    return False, None

def stop_capture():
    global _cam, _mode
    try:
        if _mode == "picamera2" and _cam is not None:
            try:
                _cam.stop()
            except Exception:
                pass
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

# small self-test when run directly
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ok = start_capture()
    print("started:", ok, "mode:", _mode)
    for i in range(5):
        ok, f = read_frame()
        print("frame", i, "ok:", ok, "type:", None if f is None else f.shape)
        time.sleep(0.2)
    stop_capture()