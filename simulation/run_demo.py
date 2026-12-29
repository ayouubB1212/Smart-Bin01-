"""The hackathon demo video, replayed through both firmwares on a simulated Arduino.

Run:  python simulation/run_demo.py            (needs g++ and matplotlib)
It uses results/demo_confidence.csv: the score our YOLO11n gave to every frame of media/vision_demo.mp4.
The ultrasonic and weight values are scripted, because the video has no sensor data. In the script,
the bottle falls into the bin 1 second after the door opens. (In the video it stays on the table.)
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integration.boards import SimulatedBoard  # noqa: E402
from integration.gate import BottleGate  # noqa: E402

TAPE_LEAVES, BOTTLE_ARRIVES = 5.6, 7.05       # seconds, read from the video
FALL_S = 1.0                                  # scripted: from "door open" to "bottle gone"


def frames():
    with open(ROOT / "results" / "demo_confidence.csv", newline="") as f:
        return [(float(r["time_s"]), float(r["confidence"])) for r in csv.DictReader(f)]


def replay(sketch, use_camera):
    """Returns the events of the board, with time 0 = first frame of the video."""
    board, gate = SimulatedBoard(sketch), BottleGate()
    board.sensors(entry=300, level=50, weight=0)
    board.run(4000)                            # let the board start
    start, sent = board.now, []
    present, bottle_leaves = None, float("inf")
    for time, confidence in frames():
        something = time < TAPE_LEAVES or BOTTLE_ARRIVES <= time < bottle_leaves
        if something != present:               # both objects look the same to the ultrasonic sensor
            board.sensors(entry=8 if something else 300, weight=200 if something else 0)
            present = something
        percent = gate.update(confidence) if use_camera else None
        if percent is not None:
            sent.append((time, percent))
            board.send(percent)
        board.run(max(0, start + time * 1000 - board.now))
        answers = board.read()
        if "OPEN" in answers and bottle_leaves == float("inf"):
            bottle_leaves = time + FALL_S
        for line in answers:
            gate.arduino_says(line)
    for _ in range(60):                        # let it finish its cycle, and read the LCD every 0.1 s
        board.run(100)
    events = [((t - start) / 1000, kind, value) for t, kind, value in board.events if t >= start]
    board.close()
    return events, sent


def spans(events, kind, on):
    """[(start, end)] of every time the door was open or the motor was on."""
    result, begin = [], None
    for time, name, value in events:
        if name == kind and value == on:
            begin = time
        elif name == kind and begin is not None:
            result.append((begin, time))
            begin = None
    return result


def plot(old, new, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    figure, (top, bottom) = plt.subplots(2, 1, figsize=(10, 5.4), sharex=True,
                                         gridspec_kw={"height_ratios": [2, 1.3]})
    times, scores = zip(*frames())
    top.plot(times, [100 * s for s in scores], color="#1f6feb", lw=2)
    top.axhline(70, color="#444", ls="--", lw=1.2)
    top.text(12.55, 72, "door threshold 70 %", ha="right", va="bottom", fontsize=9, color="#444",
             transform=top.transData)
    top.text(TAPE_LEAVES / 2, 8, "roll of tape", ha="center", fontsize=11)
    top.text((TAPE_LEAVES + BOTTLE_ARRIVES) / 2, 8, "nothing", ha="center", fontsize=11, color="#666")
    top.text(9.9, 8, "plastic bottle", ha="center", fontsize=11)
    top.set_ylabel("YOLO11n confidence (%)")
    top.set_ylim(0, 105)
    rows = [("Original\nsensors only", old), ("New\ncamera + sensors", new)]
    for y, (_, events) in enumerate(rows):
        for kind, on, color, shift in [("DOOR", "open", "#2da44e", 0.2), ("MOTOR", "on", "#d9730d", -0.2)]:
            for begin, end in spans(events, kind, on):
                bottom.barh(1 - y + shift, end - begin, left=begin, height=0.34, color=color)
    bottom.barh(0, 0, color="#2da44e", label="door open")
    bottom.barh(0, 0, color="#d9730d", label="motor on")
    bottom.set_yticks([1, 0], [name for name, _ in rows])
    bottom.set_ylim(-0.6, 1.6)
    bottom.set_xlabel("time (s)")
    bottom.legend(frameon=False, ncol=2, loc="lower right", bbox_to_anchor=(1, 1.0), fontsize=9)
    for axis in (top, bottom):
        axis.axvspan(0, TAPE_LEAVES, color="#999", alpha=0.10, lw=0)
        axis.axvspan(BOTTLE_ARRIVES, times[-1], color="#1f6feb", alpha=0.07, lw=0)
        axis.spines[["top", "right"]].set_visible(False)
    top.set_xlim(0, 14)
    figure.suptitle("The tape fools the old bin, not the new one (simulated Arduino)", fontsize=13)
    figure.tight_layout()
    figure.savefig(path, dpi=150)


if __name__ == "__main__":
    old, _ = replay("SmartBin_Controller", use_camera=False)
    new, sent = replay("SmartBin_Vision", use_camera=True)
    for name, events in [("ORIGINAL (sensors only)", old), ("NEW (camera + sensors)", new)]:
        print(name)
        for time, kind, value in events:
            if kind in ("DOOR", "MOTOR", "SERIAL"):
                print(f"  {time:5.2f} s  {kind.lower():6s} {value}")
    plot(old, new, ROOT / "results" / "tape_vs_bottle.png")
    print("Saved results/tape_vs_bottle.png")
