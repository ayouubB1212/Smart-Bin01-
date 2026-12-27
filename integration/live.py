"""Real life: webcam -> YOLO11n -> gate -> Arduino on USB.

Run:  python -m integration.live --weights best.pt --port COM3
Without --port it only shows what it would send.
"""
import argparse

import cv2
from ultralytics import YOLO

from integration.boards import RealBoard
from integration.gate import BottleGate

if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--weights", required=True)
    args.add_argument("--port")
    args.add_argument("--camera", type=int, default=0)
    args.add_argument("--threshold", type=float, default=0.70)
    options = args.parse_args()
    model, gate = YOLO(options.weights), BottleGate(options.threshold)
    bottle = [i for i, name in model.names.items() if name == "plastic-bottles"]
    if not bottle:
        raise SystemExit("This model does not know the class plastic-bottles.")
    board = RealBoard(options.port) if options.port else None
    camera = cv2.VideoCapture(options.camera)
    while True:
        ok, frame = camera.read()
        if not ok:
            break
        result = model(frame, classes=bottle, conf=0.05, verbose=False)[0]
        percent = gate.update(max(result.boxes.conf.tolist(), default=0.0))
        if percent is not None:
            print("bottle", percent, "%")
            if board:
                board.send(percent)
        for line in board.read() if board else []:
            print("Arduino:", line)
            if line.startswith("NO"):
                gate.refused()
        cv2.imshow("Smart Bin (q to quit)", result.plot())
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
    camera.release()
    cv2.destroyAllWindows()
