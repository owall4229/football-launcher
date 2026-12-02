import json
import threading
import time
from pathlib import Path
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS

app = Flask(__name__, template_folder="templates", static_folder="static")
CORS(app)

BASE_DIR = Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config.json"
STATE_PATH = BASE_DIR / "state.json"

# Shared state
state = {
    "active_route": None,
    "tracker_running": False,
    "arduino_connected": False,
    "camera_open": False,
    "distance_ft": None,
    "speed_ft_s": None,
    "time_until_throw_s": None,
    "state": "waiting",  # waiting, armed, fired
    "last_update": 0.0,
}


def load_config():
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r") as f:
            return json.load(f)
    return {"routes": {}}


def save_state():
    try:
        with open(STATE_PATH, "w") as f:
            json.dump(state, f, indent=2)
    except Exception:
        pass


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/config", methods=["GET"])
def get_config():
    cfg = load_config()
    cfg["active_route"] = state["active_route"]
    return jsonify(cfg)


@app.route("/api/route", methods=["POST"])
def set_route():
    data = request.get_json(silent=True) or {}
    route_key = data.get("route")
    cfg = load_config()
    if route_key and route_key in cfg.get("routes", {}):
        state["active_route"] = route_key
        state["last_update"] = time.time()
        save_state()
        return jsonify({"ok": True, "active_route": route_key})
    return jsonify({"ok": False}), 400


@app.route("/api/reset", methods=["POST"])
def reset():
    state["state"] = "waiting"
    state["distance_ft"] = None
    state["speed_ft_s"] = None
    state["time_until_throw_s"] = None
    state["last_update"] = time.time()
    save_state()
    return jsonify({"ok": True})


@app.route("/api/status", methods=["GET"])
def get_status():
    return jsonify(state)


@app.route("/api/status", methods=["POST"])
def post_status():
    data = request.get_json(silent=True) or {}
    # Update allowed fields
    for key in [
        "tracker_running",
        "arduino_connected",
        "camera_open",
        "distance_ft",
        "speed_ft_s",
        "time_until_throw_s",
        "state",
        "active_route",
    ]:
        if key in data:
            state[key] = data[key]
    state["last_update"] = time.time()
    save_state()
    return jsonify({"ok": True})


def init_state_from_config():
    cfg = load_config()
    # Keep existing active route if still valid
    if state["active_route"] not in cfg.get("routes", {}):
        # pick first if exists
        routes = list(cfg.get("routes", {}).keys())
        state["active_route"] = routes[0] if routes else None


if __name__ == "__main__":
    init_state_from_config()
    save_state()
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)