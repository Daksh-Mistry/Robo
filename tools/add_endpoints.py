import re, sys, pathlib
p = pathlib.Path('app.py')
s = p.read_text()
patch = '''
# --- Simple REST endpoints added by script ---
from flask import request, jsonify
@app.route("/api/servo", methods=["POST"])
def api_servo():
    # JSON: {"ch":1, "us":1500}
    j = request.get_json(silent=True) or {}
    ch = int(j.get("ch", -1))
    us = int(j.get("us", 1500))
    try:
        from components.hardware.pca9685 import create_pca
        pca = create_pca()
        pca.set_servo_us(ch, us)
        return jsonify({"ok":True, "ch":ch, "us":us})
    except Exception as e:
        return jsonify({"ok":False, "error": str(e)}), 500

@app.route("/api/mode", methods=["POST"])
def api_mode():
    # JSON: {"mode":"auto"} or "manual"
    j = request.get_json(silent=True) or {}
    m = j.get("mode")
    global CURRENT_MODE
    if m in ("auto","manual"):
        CURRENT_MODE = m
        return jsonify({"ok":True,"mode":m})
    return jsonify({"ok":False,"error":"bad mode"}),400
# --- end endpoints ---
'''
if 'api/servo' in s:
    print('endpoints already present')
else:
    # naive insert before "if __name__ == '__main__':"
    s = re.sub(r"(if __name__\\s*==\\s*['\\\"]__main__['\\\"]:\\s*)", patch + "\\n\\1", s, count=1, flags=re.M)
    p.write_text(s)
    print('patched app.py with api endpoints (backup not created).')
