<h1 align="center">EcoRecycle Smart Bin</h1>

<p align="center">
<b>A recycling bin that opens only for plastic bottles: YOLO11n sees, Arduino decides.</b><br>
First place, ENPO Oran engineering hackathon, June 2025 · Team QUARTZ
</p>

<p align="center">
<img alt="Python" src="https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white">
<img alt="YOLO11n" src="https://img.shields.io/badge/YOLO11n-Ultralytics-0B23A9">
<img alt="Arduino" src="https://img.shields.io/badge/Arduino-C++-00878F?logo=arduino&logoColor=white">
<a href="https://github.com/ayouubB1212/Smart-Bin01-/actions/workflows/tests.yml"><img alt="tests" src="https://github.com/ayouubB1212/Smart-Bin01-/actions/workflows/tests.yml/badge.svg"></a>
</p>

![A roll of tape fools the old code; the new code only accepts the bottle](media/smart_bin_demo.gif)

*The hackathon video, replayed through both firmwares. The video, the model scores and the Arduino code are real; the Arduino board and its distance and weight sensors are simulated.*

**En bref (FR) :** poubelle intelligente qui détecte les bouteilles en plastique. Un YOLO11n entraîné sur nos photos envoie son score de confiance à un Arduino, qui n'ouvre la porte qu'au-dessus de 70 %, et seulement si les capteurs sont d'accord.

## The problem

The hackathon prototype had two halves that did not talk to each other: a camera model and an Arduino with sensors. An ultrasonic sensor only knows that *something* is there, so a roll of tape could start the motor. The camera was not perfect either: it called the tape a bottle, but with low confidence.

**The fix:** use that confidence as a condition inside the Arduino code.

| On the demo video | Highest confidence | Old code (sensors only) | New code (camera + sensors) |
|---|---|---|---|
| Roll of tape | 55 % | door opens, motor runs | stays closed |
| Plastic bottle | 91 % | motor runs | door opens, then motor runs |

![Confidence over time, and what each firmware does](results/tape_vs_bottle.png)

## How it works

```mermaid
flowchart LR
    A[Camera] --> B[YOLO11n]
    B -->|confidence per frame| C{5 frames in a row<br>at 70 % or more?}
    C -->|serial: B87| D{Arduino checks}
    S[Entry distance<br>Weight<br>Bin level] --> D
    D -->|all OK| E[Open door, then crush]
    D -->|one says no| F[Stay closed<br>and say why on the LCD]
```

The Arduino has the last word. This is the heart of [the sketch](firmware/SmartBin_Vision/SmartBin_Vision.ino):

```cpp
if (confidence < MIN_CONFIDENCE)       { refuse("LOW",    "Not a bottle"); return; }
if (fillPercent() >= 100)              { refuse("FULL",   "Bin full");     return; }
```

It also refuses damaged messages, and never counts the same bottle twice.

## The model

**YOLO11n**, fine-tuned for 50 epochs on Google Colab (June 23, 2025), on a dataset of 410 photos taken by the team: 287 for training (861 images with augmentation), 82 for validation and 41 for test.

| Split | Images | Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|---|---|
| Validation (recorded at training) | 82 | 0.999 | 1.000 | 0.995 | 0.982 |
| Test (re-run, December 2026) | 41 | 0.999 | 1.000 | 1.000 | 0.981 |

**Read these scores with care.** The validation and test photos were all taken on one day, June 11, 2025, some within seconds of training photos. They do not show how the model behaves in a new place. The tape in the video is the proof: a new object still gets up to 55 %.

## Try it

You need Python 3.10+ and `g++`. No Arduino, no camera, no model file.

```bash
pip install matplotlib
python simulation/run_demo.py          # replays the video through both firmwares
python -m unittest discover -v         # 11 tests, 6 of them on the real Arduino code
```

With the hardware: flash `SmartBin_Vision.ino` on an Arduino Uno, connect it by USB, then

```bash
pip install -r requirements.txt
python -m integration.live --weights best.pt --port COM3
```

## What is real, what is not yet

| Part | Status |
|---|---|
| Trained YOLO11n, dataset, demo video | done, June 2025 |
| Arduino prototype with sensors, servo, motor output and LCD | done, June 2025 |
| Camera to Arduino link, 70 % condition | done **in simulation**, December 2026; compiles for an Arduino Uno |
| Camera + Arduino together on the real bin | **not tested yet** |
| Weight sensor | a potentiometer stands in for it |

## Next steps

1. Photos in new places, with tape, cans and glass as "not a bottle" examples.
2. Choose the threshold on those photos, not on one video.
3. Test the full chain on real hardware, with a timeout if the camera stops.

## Repository map

| Folder | Content |
|---|---|
| [`firmware/`](firmware/) | `SmartBin_Controller` (hackathon original) and `SmartBin_Vision` (new) |
| [`integration/`](integration/) | the confidence gate, the serial link and the live program |
| [`simulation/`](simulation/) | runs the real `.ino` files on a PC, with a virtual clock |
| [`vision/`](vision/) | training, inference and dataset checks |
| [`tests/`](tests/), [`results/`](results/) | tests, scores per video frame, chart |
| [`docs/`](docs/), [`notes/`](notes/) | hackathon slides, failure analysis, hardware notes |
| [`notebooks/`](notebooks/) | a separate YOLOv8m experiment, not the training run of this model |

## Team and data

Made by **Team QUARTZ**, students at École Nationale Polytechnique d'Oran (ENPO), Algeria. The camera to Arduino link was added later by Ayoub ANANI, with AI assistance.

The photos are private and are not shared here ([why](data/README_PRIVATE.txt)). To retrain with your own copy in `data/dataset/`:

```bash
python vision/train.py --dataset-root data/dataset --epochs 50
```
