"""How many different pictures are in the demo video? Does the 5-in-a-row rule still work with only those?

The file has 60 frames per second, but the recording was slower, so the same picture is repeated.
Run:  python vision/different_pictures.py       (needs opencv-python)  -> results/different_pictures.csv
"""
import csv
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integration.gate import BottleGate  # noqa: E402
from simulation.run_demo import frames  # noqa: E402

CHANGE = 0.5                                   # average change of a gray pixel (0-255) that means "new picture"

if __name__ == "__main__":
    video, last, rows, gate = cv2.VideoCapture(str(ROOT / "media" / "vision_demo.mp4")), None, [], BottleGate()
    for time, confidence in frames():
        picture = cv2.resize(cv2.cvtColor(video.read()[1], cv2.COLOR_BGR2GRAY), (480, 270), interpolation=cv2.INTER_AREA)
        if last is None or cv2.absdiff(picture, last).mean() > CHANGE:
            rows.append((time, confidence, gate.update(confidence) or ""))
        last = picture
    with open(ROOT / "results" / "different_pictures.csv", "w", newline="") as f:
        csv.writer(f).writerows([["time_s", "confidence", "gate_says_yes"], *rows])
    print(len(rows), "different pictures in", len(frames()), "frames")
    print("The gate says yes at:", [f"{time:.2f} s ({percent} %)" for time, _, percent in rows if percent])
