import cv2
import numpy as np
import json

# Real-world points (feet). Change to YOUR measured values.
# Order: top-left, top-right, bottom-right, bottom-left as seen in camera
REAL_POINTS = np.array([
    [0.0, 0.0],      # P1
    [30.0, 0.0],     # P2
    [30.0, 10.0],    # P3
    [0.0, 10.0],     # P4
], dtype=np.float32)

# Pixel points will be collected
pixel_points = []

def click_event(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:
        pixel_points.append((x, y))
        print(f"Point {len(pixel_points)}: ({x}, {y})")
        cv2.circle(frame, (x, y), 5, (0, 255, 0), -1)
        cv2.imshow("Calibration", frame)

# Open camera
cap = cv2.VideoCapture(0)  # Change to 1 if using second camera
if not cap.isOpened():
    print("Cannot open camera")
    exit()

ret, frame = cap.read()
if not ret:
    print("Cannot read frame")
    exit()

cv2.imshow("Calibration", frame)
cv2.setMouseCallback("Calibration", click_event)
print("Click the 4 markers in order: P1, P2, P3, P4 (same order as REAL_POINTS)")
print("Press 'c' to compute homography, 'q' to quit")

while True:
    cv2.imshow("Calibration", frame)
    key = cv2.waitKey(1) & 0xFF
    if key == ord('c'):
        if len(pixel_points) == 4:
            src = np.array(pixel_points, dtype=np.float32)
            H, status = cv2.findHomography(src, REAL_POINTS)
            if H is not None:
                homography_data = {
                    "H": H.tolist(),
                    "real_points": REAL_POINTS.tolist(),
                    "pixel_points": src.tolist()
                }
                with open("homography.json", "w") as f:
                    json.dump(homography_data, f, indent=2)
                print("Homography saved to homography.json")
            else:
                print("Failed to compute homography")
        else:
            print(f"Need 4 points, got {len(pixel_points)}")
    elif key == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()