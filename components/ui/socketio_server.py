"""
socketio_server.py
Real-time event server for UI.
Uses Flask-SocketIO if available.
Windows-safe (no Pi libs needed).
"""

import os
import threading
import yaml

# Lazy-import flask_socketio to avoid blocking on import
# from flask_socketio import SocketIO, emit
# (will import inside init_socketio)

# SocketIO instance created in app.py and imported here
socketio = None

# simple config helpers (mirrors app.py approach)
_CONFIG_PATH = os.path.join(os.getcwd(), "config.yaml")

def _load_config():
    try:
        with open(_CONFIG_PATH, "r") as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return {}

def _save_config(cfg: dict):
    try:
        with open(_CONFIG_PATH, "w") as f:
            yaml.safe_dump(cfg, f)
    except Exception:
        pass

def init_socketio(app):
    """Called by app.py to create SocketIO instance."""
    global socketio
    from flask_socketio import SocketIO
    socketio = SocketIO(app, cors_allowed_origins="*")
    return socketio

# --------------------------------------------------------------------
# EMIT FUNCTIONS (called from anywhere)
# --------------------------------------------------------------------

def send_ai_reply(text):
    if socketio:
        socketio.emit("ai_reply", {"text": text})

def send_log(msg):
    if socketio:
        socketio.emit("log", {"msg": msg})

def send_sensor_update(data):
    if socketio:
        socketio.emit("sensor_update", data)

def send_servo_update(data):
    if socketio:
        socketio.emit("servo_update", data)

def send_mode_update(mode):
    if socketio:
        socketio.emit("mode_update", {"mode": mode})

def send_voice_update(style):
    if socketio:
        socketio.emit("voice_update", {"voice": style})

def send_humor_update(level):
    if socketio:
        socketio.emit("humor_update", {"humor": level})

# --------------------------------------------------------------------
# RECEIVERS FROM UI
# --------------------------------------------------------------------

def configure_handlers(persona_manager, mode_callback=None):
    """
    persona_manager: global persona module
    mode_callback: function to call when UI requests mode change
    """

    @socketio.on("set_persona")
    def _set_persona(data):
        persona_manager.set_persona(data.get("persona"))
        send_persona_back()

    @socketio.on("set_voice")
    def _set_voice(data):
        persona_manager.set_voice(data.get("voice"))
        send_voice_update(persona_manager.voice)

    @socketio.on("set_humor")
    def _set_humor(data):
        persona_manager.set_humor(data.get("level", 0))
        send_humor_update(persona_manager.humor)

    @socketio.on("set_mode")
    def _set_mode(data):
        mode = data.get("mode")
        if mode_callback:
            mode_callback(mode)
        send_mode_update(mode)

def send_persona_back():
    if socketio:
        socketio.emit("persona", {})

# helper
def run_socketio(app):
    """Run the socket.io server in the same thread."""
    if socketio:
        socketio.run(app, host="0.0.0.0", port=5000)

# --- Socket handlers for UI toggles ---
from flask_socketio import emit

def _emit_config(sio):
    cfg = _load_config()
    sio.emit("config_update", cfg)

def register_socket_handlers():
    """Register event handlers that cannot be applied at import time.

    Call this after `init_socketio(app)` so `socketio` is a real SocketIO
    instance. This avoids decorators running when `socketio` is still None.
    """
    if not socketio:
        return

    @socketio.on("get_config")
    def handle_get_config():
        _emit_config(socketio)

    @socketio.on("toggle_overlay")
    def handle_toggle_overlay(data):
        cfg = _load_config()
        dev = cfg.setdefault("dev", {})
        dev["enable_overlay"] = bool(data.get("enable", True))
        _save_config(cfg)
        _emit_config(socketio)

    @socketio.on("toggle_mocker")
    def handle_toggle_mocker(data):
        cfg = _load_config()
        dev = cfg.setdefault("dev", {})
        dev["use_detection_mocker"] = bool(data.get("enable", True))
        _save_config(cfg)
        _emit_config(socketio)

    @socketio.on("set_mode")
    def handle_set_mode(data):
        cfg = _load_config()
        cfg["mode"] = data.get("mode", "auto")
        _save_config(cfg)
        _emit_config(socketio)

    @socketio.on("set_persona")
    def handle_set_persona(data):
        cfg = _load_config()
        cfg["persona"] = data.get("persona", "normal")
        _save_config(cfg)
        _emit_config(socketio)
