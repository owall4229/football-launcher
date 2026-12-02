import cv2
import mediapipe as mp
import numpy as np
import json
import time
import serial
import requests
from collections import deque
from pathlib import Path

BASE_DIR = Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config.json"
HOMOGRAPHY_PATH = BASE_DIR / "homography.json"
SERVER_URL = "http://127.0.0.1:5000"

# Load configs
with open(CONFIG_PATH, "r") as f:
    CONFIG = json.load(f)

with open(HOMOGRAPHY_PATH, "r") as f:
    H_DATA = json.load(f)

H = np.array(H_DATA["H"], dtype=np.float32)

# MediaPipe
mp_pose = mp.solutions.pose
pose = mp_pose.Pose(
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
    model_complexity=1
)

# Serial
arduino = None
try:
    arduino = serial.Serial(
        port=CONFIG.get("arduino_port", "COM3"),
        baudrate=CONFIG.get("baud_rate", 115200),
        timeout=0.5
    )
    time.sleep(2)
    print("Connected to Arduino")
except Exception as e:
    print(f"Warning: Could not connect to Arduino: {e}")
    arduino = None

class TrackerState:
    def __init__(self):
        self.last_pos_ft = None
        self.last_time = None
        self.speed_history = deque(maxlen=CONFIG.get("speed_smoothing_window", 6))
        self.smoothed_speed = 0.0
        self.has_thrown = False
        self.last_throw_time = 0.0
        self.current_route_key = None

state = TrackerState()

def post_status(payload):
    try:
        requests.post(f"{SERVER_URL}/api/status", json=payload, timeout=0.8)
    except Exception:
        pass

def get_active_route():
    try:
        r = requests.get(f"{SERVER_URL}/api/config", timeout=0.8)
        if r.ok:
            data = r.json()
            return data.get("active_route")
    except Exception:
        pass
    return None

def pixel_to_real(px, py):
    point = np.array([[[px, py]]], dtype=np.float32)
    real = cv2.perspectiveTransform(point, H)
    return float(real[0][0][0]), float(real[0][0][1])

def distance_ft(p1, p2):
    return np.sqrt((p1[0]-p2[0])**2 + (p1[1]-p2[1])**2)

def get_smoothed_speed(pos_ft, now):
    if state.last_pos_ft is not None and state.last_time is not None:
        dt = now - state.last_time
        if dt > 0.001:
            d_move = distance_ft(pos_ft, state.last_pos_ft)
            speed = d_move / dt
            state.speed_history.append(speed)
            if len(state.speed_history) > 0:
                state.smoothed_speed = float(np.mean(state.speed_history))
    state.last_pos_ft = pos_ft
    state.last_time = now

def trigger_throw():
    now = time.time()
    route = CONFIG["routes"].get(state.current_route_key) if state.current_route_key else None
    debounce = route.get("debounce_s", 2.0) if route else 2.0
    if now - state.last_throw_time < debounce:
        return
    if arduino is not None:
        try:
            arduino.write(b"T")
        except Exception:
            pass
    state.has_thrown = True
    state.last_throw_time = now
    post_status({"state": "fired"})

def main():
    cap = cv2.VideoCapture(CONFIG.get("camera_index", 0))
    camera_open = cap.isOpened()
    post_status({
        "tracker_running": True,
        "arduino_connected": arduino is not None,
        "camera_open": camera_open,
    })

    if not camera_open:
        print("Cannot open camera")
        return

    while True:
        # Check for route changes / reset
        active = get_active_route()
        if active != state.current_route_key:
            state.current_route_key = active
            state.has_thrown = False
            state.speed_history.clear()
            state.smoothed_speed = 0.0
            post_status({"state": "waiting", "active_route": active})

        ret, frame = cap.read()
        if not ret:
            post_status({"camera_open": False})
            time.sleep(0.5)
            continue
        else:
            post_status({"camera_open": True})

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = pose.process(rgb)

        status_payload = {
            "arduino_connected": arduino is not None,
            "camera_open": True,
            "tracker_running": True,
            "speed_ft_s": round(state.smoothed_speed, 3) if state.smoothed_speed is not None else None,
        }

        if results.pose_landmarks and state.current_route_key:
            lm = results.pose_landmarks.landmark
            lx, ly = lm[mp_pose.PoseLandmark.LEFT_HIP.value].x, lm[mp_pose.PoseLandmark.LEFT_HIP.value].y
            rx, ry = lm[mp_pose.PoseLandmark.RIGHT_HIP.value].x, lm[mp_pose.PoseLandmark.RIGHT_HIP.value].y
            h_px = int((lx + rx) / 2 * frame.shape[1])
            h_py = int((ly + ry) / 2 * frame.shape[0])
            pos_ft = pixel_to_real(h_px, h_py)

            now = time.time()
            get_smoothed_speed(pos_ft, now)

            route = CONFIG["routes"].get(state.current_route_key)
            if route:
                B = route["catch_point_ft"]
                d_to_b = distance_ft(pos_ft, B)
                v = state.smoothed_speed
                t_flight = route.get("t_flight_s", 0.0)
                offset_s = route.get("trigger_offset_ms", 0) / 1000.0
                min_v = route.get("min_speed_ft_s", 1.5)

                status_payload["distance_ft"] = round(d_to_b, 2)
                status_payload["speed_ft_s"] = round(v, 3)

                if not state.has_thrown:
                    status_payload["state"] = "armed"
                    if v >= min_v and d_to_b > 0.5:
                        time_to_arrive = d_to_b / v if v > 0 else 999
                        time_until_throw = time_to_arrive - t_flight - offset_s
                        status_payload["time_until_throw_s"] = round(time_until_throw, 3)
                        if time_until_throw <= 0.0:
                            trigger_throw()
                    else:
                        status_payload["time_until_throw_s"] = None
                else:
                    status_payload["state"] = "fired"
                    status_payload["time_until_throw_s"] = None
            else:
                status_payload["state"] = "waiting"
        else:
            status_payload["distance_ft"] = None
            status_payload["time_until_throw_s"] = None
            status_payload["state"] = "waiting" if not state.has_thrown else "fired"

        post_status(status_payload)
        time.sleep(0.05)  # ~20 FPS update rate to UI is plenty

    cap.release()
    post_status({"tracker_running": False, "camera_open": False})

if __name__ == "__main__":
    main()