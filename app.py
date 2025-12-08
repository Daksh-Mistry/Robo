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
        .btn { padding:10px; margin:5px; background:#444; color:white; border:none; }
        .btn:hover { background:#666; cursor:pointer; }
    </style>
    <script src="https://cdn.socket.io/4.3.2/socket.io.min.js"></script>
</head>
<body>

<h2>Robot Control Panel (DEV MODE)</h2>

<img id="video" src="/video_feed">

<h3>AI Reply:</h3>
<div id="reply" style="background:#222; padding:10px; width:90%"></div>

<h3>Log:</h3>
<div id="log"></div>

<script>
var socket = io();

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
        servo_mgr.move_relative(pan_delta_us=-(data.get("delta_us", 100)))
    elif cmd == "pan_right":
        servo_mgr.move_relative(pan_delta_us=data.get("delta_us", 100))
    elif cmd == "tilt_up":
        servo_mgr.move_relative(tilt_delta_us=-(data.get("delta_us", 100)))
    elif cmd == "tilt_down":
        servo_mgr.move_relative(tilt_delta_us=data.get("delta_us", 100))
    elif cmd == "move_to":
        servo_mgr.move_to_us(pan_us=data.get("pan_us"), tilt_us=data.get("tilt_us"))
    elif cmd == "stop":
        servo_mgr.stop_move()
    # emit back current position
    socketio.emit("servo_pos", servo_mgr.get_positions_us())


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

@app.route("/api/servo", methods=["POST"])
def api_servo():
    """
    POST JSON: {"ch": <int>, "us": <int>}
    Controls servos via existing servo manager if available.
    """
    data = request.get_json(silent=True) or {}
    try:
        ch = int(data.get("ch", -1))
        us = int(data.get("us", 1500))
    except Exception:
        return jsonify({"ok": False, "error": "bad payload"}), 400

    try:
        # try to use servo_mgr if present (this is created earlier in app.py)
        if 'servo_mgr' in globals() and servo_mgr is not None:
            servo_mgr.move_to_us(pan_us=us if ch==1 else None, tilt_us=us if ch==0 else None)
            return jsonify({"ok": True, "ch": ch, "us": us})
        else:
            # fallback: attempt to create PCA directly (works if hardware is available)
            from components.hardware.pca9685 import create_pca
            pca = create_pca()
            pca.set_servo_us(ch, us)
            return jsonify({"ok": True, "ch": ch, "us": us})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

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


if __name__ == "__main__":
    start_capture(1280, 720)

    print("Starting main robot loop...")
    threading.Thread(target=pipeline_loop, daemon=True).start()

    # Run with Flask-SocketIO
    socketio.run(app, host="0.0.0.0", port=5000, allow_unsafe_werkzeug=True)




