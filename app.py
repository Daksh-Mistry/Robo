"""
app.py (Windows development version)
Main server integrating:
- vision capture
- verifier client
- persona manager
- socketio server
- simple UI
"""

import os
import time
import threading
from flask import Flask, Response, render_template_string
from components.hardware.servo_manager import init_servo_manager, get_servo_manager
from components.ui.vision_capture import start_capture, read_frame as get_frame
from components.ai.verifier_client import send_frame
from components.ai.persona_manager import persona
from components.ai.detection_mocker import get_detections
from components.hardware.mock_hardware import mock
from components.ui.socketio_server import (
    init_socketio,
    configure_handlers,
    send_ai_reply,
    send_log,
    send_mode_update
)
from components.ui.socketio_server import register_socket_handlers

# small helper to read config.yaml (same as vision_capture)
import yaml, os, time
_CONFIG_PATH = os.path.join(os.getcwd(), "config.yaml")
def _load_config_simple():
    try:
        with open(_CONFIG_PATH, "r") as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return {}


def frame_to_bytes(frame):
    try:
        import cv2, io
        _, buf = cv2.imencode('.jpg', frame)
        return buf.tobytes()
    except Exception:
        return b''

# ----------------------------------------------------------
#  FLASK + SOCKETIO SETUP
# ----------------------------------------------------------
app = Flask(__name__)
socketio = init_socketio(app)
register_socket_handlers()

# Initialize servo manager
servo_mgr = init_servo_manager()

CURRENT_MODE = "manual"   # manual | auto
RUN_PIPELINE = True       # background loop flag


# ----------------------------------------------------------
#  SIMPLE UI (will replace with real UI later)
# ----------------------------------------------------------
HTML_UI = """
<!DOCTYPE html>
<html>
<head>
    <title>Robot UI Dev</title>
    <style>
        body { font-family: Arial; background:#111; color:white; }
        #log { width: 90%; height: 220px; overflow-y: scroll; background:#222; padding:10px; }
        #video { width: 480px; border:2px solid #333; }
        .btn { padding:10px; margin:5px; background:#444; color:white; border:none; cursor:pointer; }
        .btn:hover { background:#666; }
        .btn:disabled { background:#333; cursor:not-allowed; opacity:0.5; }
        #servo-controls { margin-top:20px; padding:10px; background:#1a1a1a; border-radius:4px; }
        #servo-status { margin:10px 0; color:#0f0; font-family:monospace; }
        #toast { position:fixed; top:10px; right:10px; background:#333; padding:10px 15px; border-radius:4px; min-width:200px; display:none; color:#fff; }
    </style>
    <script src="https://cdn.socket.io/4.3.2/socket.io.min.js"></script>
</head>
<body>

<div id="toast"></div>

<h2>Robot Control Panel (DEV MODE)</h2>

<img id="video" src="/video_feed">

<h3>AI Reply:</h3>
<div id="reply" style="background:#222; padding:10px; width:90%"></div>

<div id="servo-controls">
  <h3>Servo Control</h3>
  <div style="margin-bottom:10px;">
    <label>Step (us): <input id="step_us" type="number" value="120" style="width:80px; padding:5px;"></label>
  </div>
  <div id="servo-status">Pan: 1790us | Tilt: 1725us</div>
  <div style="text-align:center; margin:10px 0;">
    <button class="btn" id="upBtn" style="display:block; margin:5px auto;">▲ Up</button>
    <div style="text-align:center;">
      <button class="btn" id="leftBtn">◀ Left</button>
      <button class="btn" id="stopBtn" style="background:#600; margin:0 5px;">● Stop</button>
      <button class="btn" id="rightBtn">Right ▶</button>
    </div>
    <button class="btn" id="downBtn" style="display:block; margin:5px auto;">▼ Down</button>
  </div>
</div>

<h3>Log:</h3>
<div id="log"></div>

<script>
var socket = io();

// ========== SERVO CONTROL INJECTION ==========
window._pan_us = 1790;
window._tilt_us = 1725;
window._servo_busy = false;

function showToast(msg) {
  const toast = document.getElementById('toast');
  toast.innerText = msg;
  toast.style.display = 'block';
  setTimeout(() => { toast.style.display = 'none'; }, 2000);
}

function updateServoStatus() {
  const status = document.getElementById('servo-status');
  if (status) {
    status.innerText = 'Pan: ' + window._pan_us + 'us | Tilt: ' + window._tilt_us + 'us';
  }
}

async function sendServo(ch, us) {
  if (window._servo_busy) return;
  window._servo_busy = true;
  
  try {
    const resp = await fetch('/api/servo', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ch: ch, us: us })
    });
    const data = await resp.json();
    if (data.ok) {
      if (ch === 0) {
        window._tilt_us = us;
        showToast('Tilt -> ' + us + 'us');
      } else if (ch === 1) {
        window._pan_us = us;
        showToast('Pan -> ' + us + 'us');
      }
      updateServoStatus();
    } else {
      showToast('Error: ' + (data.error || 'unknown'));
    }
  } catch (e) {
    showToast('Network error: ' + e.message);
  }
  
  setTimeout(() => { window._servo_busy = false; }, 300);
}

function moveDelta(panDelta, tiltDelta) {
  const step = parseInt(document.getElementById('step_us').value) || 120;
  if (panDelta) {
    const newPan = window._pan_us + (panDelta * step);
    sendServo(1, newPan);
  }
  if (tiltDelta) {
    const newTilt = window._tilt_us + (tiltDelta * step);
    sendServo(0, newTilt);
  }
}

document.getElementById('upBtn').onclick = () => moveDelta(0, -1);
document.getElementById('downBtn').onclick = () => moveDelta(0, 1);
document.getElementById('leftBtn').onclick = () => moveDelta(-1, 0);
document.getElementById('rightBtn').onclick = () => moveDelta(1, 0);
document.getElementById('stopBtn').onclick = () => {
  socket.emit('servo_command', {cmd: 'stop'});
  showToast('Stop sent');
};

document.addEventListener('keydown', (ev) => {
  if (ev.key === 'ArrowLeft') moveDelta(-1, 0);
  if (ev.key === 'ArrowRight') moveDelta(1, 0);
  if (ev.key === 'ArrowUp') moveDelta(0, -1);
  if (ev.key === 'ArrowDown') moveDelta(0, 1);
});

socket.on("ai_reply", function(data){
    document.getElementById("reply").innerText = data.text;
});

socket.on("log", function(data){
    var box = document.getElementById("log");
    box.innerHTML += data.msg + "<br>";
    box.scrollTop = box.scrollHeight;
});
</script>

</body>
</html>
"""


@app.route("/")
def index():
    try:
        path = os.path.join(os.getcwd(), "index.html")
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception:
        return render_template_string(HTML_UI)


@app.route("/test_frame")
def test_frame():
    """Return the latest JPEG frame as a single image (not streaming)."""
    if _latest_frame_jpeg is None:
        return "No frame available yet", 503
    
    return Response(_latest_frame_jpeg, mimetype="image/jpeg")


# ----------------------------------------------------------
#  MJPEG STREAMING ENDPOINT
# Global variable to store the latest frame for streaming
_latest_frame_jpeg = None

# ----------------------------------------------------------
#  MJPEG STREAMING ENDPOINT
# ----------------------------------------------------------
@app.route("/video_feed")
def video_feed():
    """Serve MJPEG stream by continuously sending frames."""
    import time as time_module
    
    def stream():
        while True:
            try:
                frame_data = _latest_frame_jpeg  # No lock, just read
                if frame_data is None:
                    time_module.sleep(0.05)
                    continue
                
                boundary = b'--frame\r\n'
                header = b'Content-Type: image/jpeg\r\nContent-Length: ' + str(len(frame_data)).encode() + b'\r\n\r\n'
                footer = b'\r\n'
                
                yield boundary + header + frame_data + footer
                
            except Exception:
                time_module.sleep(0.1)
    
    return Response(stream(), mimetype='multipart/x-mixed-replace; boundary=frame')


# ----------------------------------------------------------
#  MODE MANAGEMENT (from UI)
# ----------------------------------------------------------
def change_mode(new_mode):
    global CURRENT_MODE
    CURRENT_MODE = new_mode
    send_log(f"[MODE] Switched to {new_mode}")
    send_mode_update(new_mode)


# Register handlers
# Register handlers
configure_handlers(persona_manager=persona, mode_callback=change_mode)

# ----------------------------------------------------------
#  CHAT HANDLER (UI ? Backend)
# ----------------------------------------------------------
@socketio.on("chat_message")
def chat_message(data):
    text = data.get("text", "")
    # persona manager generates final styled reply
    ai_text = persona.format_reply(text)
    send_ai_reply(ai_text)
    send_log(f"[CHAT] User: {text}")
    send_log(f"[CHAT] AI: {ai_text}")


# ----------------------------------------------------------
#  SERVO COMMAND HANDLER (UI manual controls)
# ----------------------------------------------------------
@socketio.on("servo_command")
def handle_servo_command(data):
    """Handle manual servo commands from UI."""
    cmd = data.get("cmd")
    if cmd == "pan_left":
        delta = data.get("delta_us", 100)
        servo_mgr.move_relative(pan_delta_us=-delta)
        try: send_log(f"[SERVO] pan_left delta={delta}")
        except Exception: pass
    elif cmd == "pan_right":
        delta = data.get("delta_us", 100)
        servo_mgr.move_relative(pan_delta_us=delta)
        try: send_log(f"[SERVO] pan_right delta={delta}")
        except Exception: pass
    elif cmd == "tilt_up":
        delta = data.get("delta_us", 100)
        servo_mgr.move_relative(tilt_delta_us=-delta)
        try: send_log(f"[SERVO] tilt_up delta={delta}")
        except Exception: pass
    elif cmd == "tilt_down":
        delta = data.get("delta_us", 100)
        servo_mgr.move_relative(tilt_delta_us=delta)
        try: send_log(f"[SERVO] tilt_down delta={delta}")
        except Exception: pass
    elif cmd == "move_to":
        p = data.get("pan_us")
        t = data.get("tilt_us")
        servo_mgr.move_to_us(pan_us=p, tilt_us=t)
        try: send_log(f"[SERVO] move_to pan={p} tilt={t}")
        except Exception: pass
    elif cmd == "stop":
        servo_mgr.stop_move()
        try: send_log(f"[SERVO] stop")
        except Exception: pass
    # emit back current position
    socketio.emit("servo_pos", servo_mgr.get_positions_us())


@socketio.on("request_servo_pos")
def handle_request_servo_pos():
    try:
        socketio.emit("servo_pos", servo_mgr.get_positions_us())
    except Exception as e:
        try:
            send_log(f"[SERVO] request_servo_pos error: {e}")
        except Exception:
            pass


# ----------------------------------------------------------
#  AI PIPELINE LOOP
# ----------------------------------------------------------
def pipeline_loop():
    global _latest_frame_jpeg
    send_log("[SYSTEM] Pipeline started.")

    while RUN_PIPELINE:
        # Always capture frame for streaming, regardless of mode
        ok, frame_bgr = get_frame()
        if not ok or frame_bgr is None:
            time.sleep(0.05)
            continue
        frame = frame_bgr

        # Store JPEG for streaming (without lock for speed)
        try:
            import cv2
            _, jpeg_data = cv2.imencode('.jpg', frame_bgr, [cv2.IMWRITE_JPEG_QUALITY, 80])
            _latest_frame_jpeg = jpeg_data.tobytes()
        except Exception:
            pass

        # Skip AI processing if not in auto mode
        if CURRENT_MODE != "auto":
            time.sleep(0.1)
            continue
        frame_bytes = frame if isinstance(frame, (bytes, bytearray)) else None
        if frame_bytes is None:
            try:
                import cv2
                frame_bytes = cv2.imencode('.jpg', frame)[1].tobytes()
            except Exception:
                frame_bytes = b""

        # basic detections fallback (keep existing mocker available)
        try:
            detections = get_detections(frame)
        except Exception:
            detections = []

        # --- APPLY ACTIONS (config-controlled, safe) ---
        cfg = _load_config_simple()
        mode = cfg.get("mode", "auto")

        # persona update if requested in config
        persona_name = cfg.get("persona")
        try:
            from components.ai.persona_manager import persona as persona_manager
            if persona_name and hasattr(persona_manager, "set_persona"):
                persona_manager.set_persona(persona_name)
        except Exception:
            pass

        # prepare sensors / robot_state (best-effort)
        sensors = getattr(mock, 'sensors', None)
        robot_state = getattr(mock, 'state', None)

        actions = []
        resp = None
        if mode == "auto":
            try:
                resp = send_frame(frame_bytes=frame_bytes, detections=detections, sensors=sensors, robot_state=robot_state)
                actions = resp.get("actions", []) if isinstance(resp, dict) else []
            except Exception:
                actions = []
        else:
            # manual mode: do not actuate hardware; optionally request verification for UI
            actions = []

        # Apply actions only when in auto
        if mode == "auto" and actions:
            for act in actions:
                if isinstance(act, dict):
                    try:
                        # Handle servo movements
                        if act.get("type") == "move":
                            pan_delta = act.get("pan_delta_us", 0)
                            tilt_delta = act.get("tilt_delta_us", 0)
                            servo_mgr.move_relative(pan_delta_us=pan_delta, tilt_delta_us=tilt_delta)
                        elif act.get("type") == "goto":
                            servo_mgr.move_to_us(pan_us=act.get("pan_us"), tilt_us=act.get("tilt_us"))
                        elif act.get("type") == "stop":
                            servo_mgr.stop_move()
                        # Handle other hardware (pump, etc.)
                        elif act.get("type") == "pump":
                            hw = mock
                            try:
                                hw.pump(act.get("on", False))
                            except Exception:
                                pass
                    except Exception:
                        continue

        # --- AI/NLP via persona manager (use verifier response if available) ---
        try:
            explain_text = resp.get("explain", "ok") if isinstance(resp, dict) and resp is not None else "ok"
            ai_reply = persona.format_reply(explain_text)
            send_ai_reply(ai_reply)
            send_log(f"[AI] {ai_reply}")
        except Exception:
            pass

        time.sleep(0.12)   # ~8 FPS loop


# ----------------------------------------------------------
#  MAIN ENTRY POINT
# ----------------------------------------------------------

# --- Simple REST endpoints (auto-inserted) ---
from flask import request, jsonify
import logging as std_logging
import traceback as traceback_mod

# Fallback PCA cache (used when servo_mgr unavailable)
_pca_fallback = None

def _ensure_pca():
    """
    Returns a PCA wrapper object (cached) or raises exception.
    Used as fallback when servo_mgr is not available.
    """
    global _pca_fallback
    if _pca_fallback is not None:
        return _pca_fallback
    try:
        from components.hardware.pca9685 import create_pca
        _pca_fallback = create_pca()
        if _pca_fallback is None:
            raise RuntimeError("create_pca() returned None")
        return _pca_fallback
    except Exception as e:
        raise RuntimeError(f"Failed to initialize PCA fallback: {e}")

@app.route("/api/servo", methods=["POST"])
def api_servo():
    """
    POST JSON: {"ch": <int>, "us": <int>}
    Controls servos via servo_mgr or PCA fallback.
    Returns: {"ok": true/false, "ch": ch, "us": us, "method": "<method>", "error": "...", "trace": "..."}
    """
    data = request.get_json(silent=True) or {}
    try:
        ch = int(data.get("ch", -1))
        us = int(data.get("us", 1500))
    except Exception as e:
        return jsonify({"ok": False, "error": "bad payload: ch and us must be integers"}), 400

    try:
        # Validate channel
        if ch < 0 or ch > 15:
            return jsonify({"ok": False, "error": f"invalid channel {ch} (0-15)"}), 400

        # Load config for clamping
        cfg = _load_config_simple()
        pan_min = cfg.get("pan_min_us", 500)
        pan_max = cfg.get("pan_max_us", 2500)
        tilt_min = cfg.get("tilt_min_us", 500)
        tilt_max = cfg.get("tilt_max_us", 2500)
        
        # Clamp us based on channel
        if ch == 1:  # pan
            us = max(pan_min, min(pan_max, us))
        elif ch == 0:  # tilt
            us = max(tilt_min, min(tilt_max, us))

        method_used = None

        # Try servo_mgr first
        if 'servo_mgr' in globals() and servo_mgr is not None:
            try:
                if ch == 0:
                    servo_mgr.set_direct_us(0, us)  # tilt
                elif ch == 1:
                    servo_mgr.set_direct_us(1, us)  # pan
                else:
                    # For other channels, try fallback
                    raise RuntimeError(f"servo_mgr does not support channel {ch}")
                method_used = "servo_mgr"
                send_log(f"[SERVO] ch={ch} us={us} via servo_mgr (success)")
                try:
                    # notify UI of new positions
                    if 'servo_mgr' in globals() and servo_mgr is not None:
                        socketio.emit("servo_pos", servo_mgr.get_positions_us())
                except Exception:
                    pass
                return jsonify({"ok": True, "ch": ch, "us": us, "method": method_used}), 200
            except Exception as e:
                std_logging.warning(f"servo_mgr attempt failed: {e}, trying PCA fallback")
                send_log(f"[SERVO] servo_mgr failed, trying fallback: {e}")

        # Try PCA fallback
        try:
            pca = _ensure_pca()
            # Try set_servo_us first (preferred)
            if hasattr(pca, 'set_servo_us'):
                pca.set_servo_us(ch, us)
                method_used = "pca.set_servo_us"
            # Fallback to set_servo_angle
            elif hasattr(pca, 'set_servo_angle'):
                # Convert us to angle (0-180) using config ranges
                if ch == 1:
                    ratio = (us - pan_min) / float(pan_max - pan_min)
                else:
                    ratio = (us - tilt_min) / float(tilt_max - tilt_min)
                angle = max(0, min(180, int(ratio * 180)))
                pca.set_servo_angle(ch, angle)
                method_used = "pca.set_servo_angle"
            else:
                raise RuntimeError("PCA wrapper has no set_servo_us or set_servo_angle")

            send_log(f"[SERVO] ch={ch} us={us} via {method_used} (success)")
            try:
                if 'servo_mgr' in globals() and servo_mgr is not None:
                    socketio.emit("servo_pos", servo_mgr.get_positions_us())
            except Exception:
                pass
            return jsonify({"ok": True, "ch": ch, "us": us, "method": method_used}), 200

        except Exception as e:
            send_log(f"[SERVO] PCA fallback failed: {e}")
            raise

    except Exception as e:
        err_msg = str(e)
        trace = traceback_mod.format_exc()
        std_logging.exception(f"[SERVO API] Error ch={ch} us={us}: {err_msg}")
        send_log(f"[SERVO ERROR] {err_msg}")
        return jsonify({
            "ok": False,
            "ch": ch,
            "us": us,
            "error": err_msg,
            "trace": trace
        }), 500

@app.route("/api/mode", methods=["POST"])
def api_mode():
    """
    POST JSON: {"mode": "auto"} or {"mode":"manual"}
    Switches CURRENT_MODE variable (if present).
    """
    data = request.get_json(silent=True) or {}
    m = data.get("mode")
    if m not in ("auto", "manual"):
        return jsonify({"ok": False, "error": "invalid mode"}), 400
    try:
        # set global CURRENT_MODE if available
        if 'CURRENT_MODE' in globals():
            globals()['CURRENT_MODE'] = m
        # notify UI / socket if function exists
        if 'send_mode_update' in globals():
            try:
                send_mode_update(m)
            except Exception:
                pass
        return jsonify({"ok": True, "mode": m})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500
# --- end auto-inserted endpoints ---

# ----------------------------------------------------------
#  DRIVE SUPPORT (motor/wheel control)
# ----------------------------------------------------------
def drive_action(dir, power):
    """
    Safe drive helper: attempt hardware drive or fallback to mock.
    dir: "forward"|"back"|"left"|"right"|"stop"
    power: 0-100
    Returns True/False for success.
    """
    try:
        # Try to import and call hardware drive
        from components.hardware import mock_hardware
        if hasattr(mock_hardware, 'drive'):
            mock_hardware.drive(dir, power)
        else:
            raise AttributeError("drive function not found")
    except Exception as e:
        # Fallback: just log as mock
        pass
    
    try:
        send_log(f"[DRIVE] {dir} {power}")
        socketio.emit("drive_status", {"dir": dir, "power": power, "ok": True})
    except Exception:
        pass
    
    return True

@app.route("/api/drive", methods=["POST"])
def api_drive():
    """
    POST JSON: {"dir": "forward"|"back"|"left"|"right"|"stop", "power": 0-100}
    Controls robot movement.
    """
    data = request.get_json(silent=True) or {}
    try:
        dir = data.get("dir", "stop")
        power = int(data.get("power", 0))
    except Exception:
        return jsonify({"ok": False, "error": "bad payload: dir and power required"}), 400
    
    # Validate inputs
    if dir not in ("forward", "back", "left", "right", "stop"):
        return jsonify({"ok": False, "error": f"invalid dir '{dir}'"}), 400
    if power < 0 or power > 100:
        return jsonify({"ok": False, "error": f"power must be 0-100, got {power}"}), 400
    
    try:
        ok = drive_action(dir, power)
        if ok:
            return jsonify({"ok": True, "dir": dir, "power": power}), 200
        else:
            return jsonify({"ok": False, "error": "drive_action failed"}), 500
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@socketio.on("drive_command")
def handle_drive_command(data):
    """Handle drive commands from UI via socket."""
    try:
        dir = data.get("dir", "stop")
        power = int(data.get("power", 0))
        
        if dir not in ("forward", "back", "left", "right", "stop"):
            send_log(f"[DRIVE] invalid dir: {dir}")
            return
        if power < 0 or power > 100:
            send_log(f"[DRIVE] invalid power: {power}")
            return
        
        drive_action(dir, power)
    except Exception as e:
        send_log(f"[DRIVE] socket error: {e}")

# --- end drive endpoints ---

if __name__ == "__main__":
    print("Initializing camera...")
    #start_capture(1280, 720)  # Lazy init on first frame request

    print("Starting main robot loop...")
    threading.Thread(target=pipeline_loop, daemon=True).start()

    # Run with Flask-SocketIO
    print("Starting Flask-SocketIO server on 0.0.0.0:5000...")
    socketio.run(app, host="0.0.0.0", port=5000, allow_unsafe_werkzeug=True)




