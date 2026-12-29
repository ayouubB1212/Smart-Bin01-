"""Makes the demo video harder to read, and saves how sure the model is on every second frame (30 per second).

Run:  python vision/stress_video.py --weights best.pt        -> results/stress_confidence.csv
"""
import argparse
import csv
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
random = np.random.default_rng(0)


def tilt(image, degrees):
    h, w = image.shape[:2]
    return cv2.warpAffine(image, cv2.getRotationMatrix2D((w / 2, h / 2), degrees, 1), (w, h),
                          borderMode=cv2.BORDER_REPLICATE)


def far(image):
    """Half the size, on a grey background: the object looks twice as far."""
    h, w = image.shape[:2]
    small, big = cv2.resize(image, (w // 2, h // 2)), np.full_like(image, 114)
    big[h // 4:h // 4 + h // 2, w // 4:w // 4 + w // 2] = small
    return big


def moving(image, length=25):
    kernel = np.zeros((length, length))
    kernel[length // 2] = 1 / length
    return cv2.filter2D(image, -1, kernel)


CONDITIONS = {
    "as filmed": lambda image: image,
    "dark (40 %)": lambda image: cv2.convertScaleAbs(image, alpha=0.4),
    "too bright (170 %)": lambda image: cv2.convertScaleAbs(image, alpha=1.7),
    "moving blur": moving,
    "grainy": lambda image: np.clip(image + random.normal(0, 25, image.shape), 0, 255).astype(np.uint8),
    "tilted 30 degrees": lambda image: tilt(image, 30),
    "mirror": lambda image: cv2.flip(image, 1),
    "twice as far": far,
}

if __name__ == "__main__":
    from ultralytics import YOLO
    args = argparse.ArgumentParser()
    args.add_argument("--weights", required=True)
    args.add_argument("--video", default=str(ROOT / "media" / "vision_demo.mp4"))
    options = args.parse_args()
    model, video = YOLO(options.weights), cv2.VideoCapture(options.video)
    bottle = [i for i, name in model.names.items() if name == "plastic-bottles"]
    fps, number, saved = video.get(cv2.CAP_PROP_FPS), 0, 0
    file = open(ROOT / "results" / "stress_confidence.csv", "w", newline="")
    table = csv.writer(file)
    table.writerow(["time_s", *CONDITIONS])
    while True:
        ok, frame = video.read()
        if not ok:
            break
        if number % 2 == 0:
            images = [np.ascontiguousarray(change(frame)) for change in CONDITIONS.values()]
            results = model.predict(images, classes=bottle, conf=0.05, verbose=False)
            scores = [max(r.boxes.conf.tolist(), default=0) for r in results]
            table.writerow([f"{number / fps:.3f}"] + [f"{score:.3f}" for score in scores])
            file.flush()                       # the run is long: keep what is done if it stops
            saved += 1
        number += 1
    file.close()
    print(saved, "frames x", len(CONDITIONS), "conditions saved in results/stress_confidence.csv")
