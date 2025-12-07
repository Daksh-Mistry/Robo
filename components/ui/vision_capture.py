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

import cv2

# Configurable defaults
DEVICE_PATH = "/dev/video0"
REQUEST_SIZE = (1280, 720)  # width, height
CAPTURE_FPS = 20

# Internal state
_cam = None
_mode = None  # "picamera2", "v4l2", or "mock"

def start_capture(width=None, height=None, fps=None):
    global _cam, _mode
    w = width or REQUEST_SIZE[0]
    h = height or REQUEST_SIZE[1]
    fps = fps or CAPTURE_FPS

    if PICAMERA2_AVAILABLE:
        try:
            picam = Picamera2()
            config = picam.create_preview_configuration({"size": (w, h)})
            picam.configure(config)
            picam.start()
            _cam = picam
            _mode = "picamera2"
            logger.info("Camera: started Picamera2 %dx%d", w, h)
            return True
        except Exception as e:
            logger.warning("Picamera2 start failed: %s. Falling back to V4L2.", e)

    # Fallback to OpenCV V4L2
    try:
        cap = cv2.VideoCapture(DEVICE_PATH, cv2.CAP_V4L2)
        # request resolution
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        cap.set(cv2.CAP_PROP_FPS, fps)
        # small sleep to let device warm up
        time.sleep(0.15)
        if cap.isOpened():
            _cam = cap
            _mode = "v4l2"
            logger.info("Camera: started V4L2 %s (%dx%d)", DEVICE_PATH, w, h)
            return True
        else:
            logger.warning("V4L2 VideoCapture failed to open.")
    except Exception as e:
        logger.exception("V4L2 start exception: %s", e)

    # Last resort: mock
    _cam = None
    _mode = "mock"
    logger.error("No camera available, switching to MOCK mode.")
    return False
def read_frame(timeout_s=1.0):
    """
    Returns (ok, frame_bgr)
    ok = False => no frame (mock or failure)
    """
    global _cam, _mode

    if _mode == "picamera2" and _cam is not None:
        try:
            start = time.time()
            arr = _cam.capture_array(timeout=timeout_s)
            # arr may be HxWx3 (RGB) or HxWx4 (RGBA) or other; normalize
            if arr is None:
                return False, None
            if arr.ndim == 3 and arr.shape[2] == 4:
                arr = arr[:, :, :3]
            # Picamera2 returns RGB by default; convert to BGR for OpenCV consumers
            bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
            return True, bgr
        except Exception as e:
            logger.warning("Picamera2 read failed: %s", e)
            return False, None

    if _mode == "v4l2" and _cam is not None:
        try:
            ok, frame = _cam.read()
            if not ok or frame is None:
                return False, None
            # frame is usually BGR already
            return True, frame
        except Exception as e:
            logger.warning("V4L2 read failed: %s", e)
            return False, None

    # Mock path: return placeholder image or None
    return False, None

def stop_capture():
    global _cam, _mode
    try:
        if _mode == "picamera2" and _cam is not None:
            _cam.stop()
        elif _mode == "v4l2" and _cam is not None:
            _cam.release()
    except Exception as e:
        logger.warning("Error stopping camera: %s", e)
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