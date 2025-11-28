import time
import json
import base64
import random
import logging
import os
import requests
import yaml

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('VerifierClient')

CONFIG_FILE = 'config.yaml'

def _load_config():
    """Safe config loader with defaults."""
    defaults = {
        'network': {
            'verifier_host': 'auto',
            'verifier_port': 8000,
            'auth_token': None
        },
        'safety': {
            'verifier_timeout_sec': 2.0
        }
    }
    
    if not os.path.exists(CONFIG_FILE):
        logger.warning(f"{CONFIG_FILE} not found. Using defaults.")
        return defaults

    try:
        with open(CONFIG_FILE, 'r') as f:
            user_config = yaml.safe_load(f) or {}
        
        # Merge safely (shallow merge for top-level keys used here)
        config = defaults.copy()
        for section in ['network', 'safety']:
            if section in user_config:
                config[section].update(user_config[section])
        return config
    except Exception as e:
        logger.error(f"Failed to load config: {e}. Using defaults.")
        return defaults

def _get_mock_response(latency_ms, error_msg=None):
    """Returns a deterministic mock response adhering to schema."""
    response = {
        "allowed": True,
        "actions": ["proceed_nominal"],
        "explain": "Mock verification: System nominal.",
        "require_confirm": False,
        "_latency_ms": round(latency_ms, 2)
    }
    
    if error_msg:
        response["allowed"] = False
        response["actions"] = ["stop", "alert_operator"]
        response["explain"] = f"Verification failed: {error_msg}"
        response["require_confirm"] = True
        response["error"] = error_msg
        response["fallback"] = True
        
    return response

def send_frame(frame_bytes=None, detections=None, sensors=None, robot_state=None):
    """
    Sends robot context to verifier service with retry logic and fallback.
    """
    start_time = time.time()
    config = _load_config()
    
    # Extract config values
    host = config['network'].get('verifier_host', 'auto')
    port = config['network'].get('verifier_port', 8000)
    timeout = config['safety'].get('verifier_timeout_sec', 2.0)
    auth_token = config['network'].get('auth_token')
    
    # 1. Check for Auto/Mock mode
    if not host or host == 'auto':
        return _get_mock_response((time.time() - start_time) * 1000)

    # 2. Prepare Payload
    payload = {
        "timestamp": start_time,
        "detections": detections or [],
        "sensors": sensors or {},
        "robot_state": robot_state or "unknown"
    }

    # Conditional Image Upload (< 200KB)
    if frame_bytes:
        if len(frame_bytes) < 200 * 1024:
            try:
                payload["frame_b64"] = base64.b64encode(frame_bytes).decode('utf-8')
            except Exception as e:
                logger.warning(f"Failed to encode frame: {e}")
        else:
            logger.info("Frame skipped (exceeds 200KB limit)")

    # 3. Prepare Request
    url = f"http://{host}:{port}/api/verify"
    headers = {"Content-Type": "application/json"}
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"

    # 4. Retry Loop (Max 2 attempts)
    max_attempts = 2
    last_error = None

    for attempt in range(1, max_attempts + 1):
        try:
            req_start = time.time()
            resp = requests.post(
                url, 
                json=payload, 
                headers=headers, 
                timeout=timeout
            )
            resp.raise_for_status()
            
            data = resp.json()
            
            # Ensure schema compliance
            required_keys = ["allowed", "actions", "explain", "require_confirm"]
            for k in required_keys:
                if k not in data:
                    data[k] = None # Or set default values
            
            data["_latency_ms"] = round((time.time() - start_time) * 1000, 2)
            return data

        except requests.exceptions.RequestException as e:
            last_error = str(e)
            logger.warning(f"Attempt {attempt}/{max_attempts} failed: {e}")
            
            # Backoff if we have retries left
            if attempt < max_attempts:
                # Exponential backoff: 0.2s * 2^(attempt-1) + jitter
                delay = 0.2 * (2 ** (attempt - 1)) + random.uniform(0, 0.1)
                time.sleep(delay)

    # 5. Failure / Fallback
    logger.error("All verification attempts failed. Returning fallback.")
    return _get_mock_response(
        latency_ms=(time.time() - start_time) * 1000,
        error_msg=f"Connection failure after {max_attempts} attempts: {last_error}"
    )

if __name__ == "__main__":
    # --- CLI Test Block ---
    print("--- Running Verifier Client Test ---")
    
    # Create a dummy config if it doesn't exist for the test
    if not os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'w') as f:
            yaml.dump({
                'network': {'verifier_host': 'auto', 'verifier_port': 9000},
                'safety': {'verifier_timeout_sec': 1.5}
            }, f)
        print(f"Created temporary {CONFIG_FILE} for testing.")

    # Dummy Data
    dummy_frame = b'\x00' * 1024 # 1KB
    dummy_detections = [{"box": [10, 10, 50, 50], "class": "obstacle", "score": 0.9}]
    dummy_sensors = {"battery_voltage": 12.4, "lidar_min_dist": 1.2}
    dummy_state = "NAVIGATING"

    print(f"Sending request with state: {dummy_state}...")
    result = send_frame(
        frame_bytes=dummy_frame,
        detections=dummy_detections,
        sensors=dummy_sensors,
        robot_state=dummy_state
    )

    print("\n--- Response Received ---")
    print(json.dumps(result, indent=2))
    print("-------------------------") 
