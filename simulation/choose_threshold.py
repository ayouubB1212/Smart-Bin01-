"""Which threshold, and how many frames in a row, accept the bottle and refuse the tape?

First:  python vision/stress_video.py --weights best.pt     -> results/stress_confidence.csv (the scores)
Then:   python simulation/choose_threshold.py               -> results/threshold_study.png and .csv
The scores come from YOLO11n and the decision from the real BottleGate. The Arduino is not used here.
Warning: 8 versions of ONE video are not 8 independent tests.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from integration.gate import BottleGate  # noqa: E402
from simulation.run_demo import BOTTLE_ARRIVES  # noqa: E402

THRESHOLDS = range(5, 100, 5)                  # percent
FRAMES = (1, 3, 5, 10, 15)                     # in a row, at 30 per second


def judge(scores, threshold, frames):
    """scores = [(time, confidence)]. Returns (bottle accepted, tape refused)."""
    gate = BottleGate(threshold, frames)
    said_yes = [time for time, confidence in scores if gate.update(confidence) is not None]
    return any(t >= BOTTLE_ARRIVES for t in said_yes), not any(t < BOTTLE_ARRIVES for t in said_yes)


def read_versions(path):
    """{"dark (40 %)": [(time, confidence), ...], ...}"""
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    names = [name for name in rows[0] if name != "time_s"]
    return {name: [(float(r["time_s"]), float(r[name])) for r in rows] for name in names}


def different_pictures(scores):
    """The video repeats its pictures: keep one score per different picture."""
    with open(ROOT / "results" / "different_pictures.csv", newline="") as f:
        changes = [float(r["time_s"]) for r in csv.DictReader(f)]
    return [next((s for s in scores if s[0] >= t), scores[-1]) for t in changes]


def plot(good, total, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    figure, axis = plt.subplots(figsize=(10, 3.6))
    axis.imshow([[good[t, n] for t in THRESHOLDS] for n in FRAMES], cmap="Blues", vmin=0, vmax=total, aspect="auto")
    for y, n in enumerate(FRAMES):
        for x, t in enumerate(THRESHOLDS):
            axis.text(x, y, good[t, n], ha="center", va="center", color="white" if good[t, n] > total / 2 else "black",
                      weight="bold" if (t, n) == (70, 5) else "normal")
    axis.set_xticks(range(len(THRESHOLDS)), THRESHOLDS)
    axis.set_yticks(range(len(FRAMES)), FRAMES)
    axis.set_xlabel("threshold (%)")
    axis.set_ylabel("frames in a row")
    axis.set_title(f"Versions of the demo video (out of {total}) with bottle accepted and tape refused\n"
                   "bold: our setting. Only one video.", fontsize=11)
    figure.tight_layout()
    figure.savefig(path, dpi=150)


if __name__ == "__main__":
    versions = read_versions(ROOT / "results" / "stress_confidence.csv")
    settings = [(t, n) for t in THRESHOLDS for n in FRAMES]
    good = {(t, n): sum(judge(s, t / 100, n) == (True, True) for s in versions.values()) for t, n in settings}
    once = [different_pictures(s) for s in versions.values()]
    good_once = {(t, n): sum(judge(s, t / 100, n) == (True, True) for s in once) for t, n in settings}
    with open(ROOT / "results" / "threshold_study.csv", "w", newline="") as f:
        csv.writer(f).writerows([["threshold", "frames", "good_versions", "good_versions_without_repeated_pictures"],
                                 *([*s, good[s], good_once[s]] for s in settings)])
    plot(good, len(versions), ROOT / "results" / "threshold_study.png")
    print("At 70 % and 5 frames:")
    for name, scores in versions.items():
        bottle, tape = judge(scores, 0.70, 5)
        print(f"  {name:20s} bottle {'accepted' if bottle else 'REFUSED (wrong)'}, "
              f"tape {'refused' if tape else 'ACCEPTED (wrong)'}")
    print("Saved results/threshold_study.csv and .png")
