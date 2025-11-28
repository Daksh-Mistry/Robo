"""
detection_mocker.py
Generates moving/mock detections for development:
- returns list of detection dicts: {label, confidence, bbox}
- maintains internal state so bbox moves smoothly across frames
"""
import random, time

_state = {
    "x": 120,
    "y": 90,
    "dx": 4,
    "dy": 2,
    "last_ts": time.time()
}

def _clamp(v, a, b):
    return max(a, min(b, v))

def get_detections(frame=None, width=640, height=480):
    """Return detections list. Uses frame size hints (not required)."""
    # update simple physics
    s = _state
    s["x"] += s["dx"] + random.uniform(-1,1)
    s["y"] += s["dy"] + random.uniform(-0.5,0.5)

    # bounce off edges
    if s["x"] < 40 or s["x"] > width - 80:
        s["dx"] = -s["dx"]
    if s["y"] < 40 or s["y"] > height - 80:
        s["dy"] = -s["dy"]

    s["x"] = _clamp(s["x"], 30, width-60)
    s["y"] = _clamp(s["y"], 30, height-60)

    # build bbox around center
    w = random.randint(40, 120)
    h = int(w * 0.6)
    x1 = int(s["x"])
    y1 = int(s["y"])
    bbox = [x1, y1, w, h]

    # confidence varies a bit
    conf = round(0.6 + random.random()*0.4, 2)

    # Occasionally produce no detection to simulate misses
    if random.random() < 0.07:
        return []

    return [{"label": "fire", "confidence": conf, "bbox": bbox}]
