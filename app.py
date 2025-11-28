"""
app.py - Flask UI stub (mock-friendly)
Run on Windows for UI dev. Uses simple endpoints and serves a placeholder page.
"""
from flask import Flask, render_template_string, jsonify
import os, yaml

BASE = os.getcwd()
CFG_PATH = os.path.join(BASE, "config.yaml")
app = Flask(__name__)

INDEX_HTML = """<!doctype html>
<html>
<head><title>Robo 2 - UI (Stub)</title></head>
<body>
<h1>Robo 2 - UI (Stub)</h1>
<p>Mode: <span id="mode">manual (stub)</span></p>
<button onclick="fetch('/api/mode/auto').then(()=>alert('mode set to auto (stub)'))">Set Auto (stub)</button>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(INDEX_HTML)

@app.route("/api/config")
def api_config():
    if os.path.exists(CFG_PATH):
        return jsonify(yaml.safe_load(open(CFG_PATH)))
    return jsonify({"error":"no config.yaml"})

@app.route("/api/mode/<m>")
def set_mode(m):
    # stub: pretend to change mode
    return jsonify({"mode":m})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
