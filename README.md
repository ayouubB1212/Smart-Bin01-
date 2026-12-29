<h1 align="center">EcoRecycle Smart Bin</h1>

<p align="center">
<b>A recycling bin that should open only for plastic bottles: YOLO11n sees, Arduino decides. The full chain works in simulation, not yet on the real bin.</b><br>
First place, ENPO Oran engineering hackathon, June 2025 · Team QUARTZ
</p>

<p align="center">
<img alt="Python" src="https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white">
<img alt="YOLO11n" src="https://img.shields.io/badge/YOLO11n-Ultralytics-0B23A9">
<img alt="Arduino" src="https://img.shields.io/badge/Arduino-C++-00878F?logo=arduino&logoColor=white">
<a href="https://github.com/ayouubB1212/Smart-Bin01-/actions/workflows/tests.yml"><img alt="tests" src="https://github.com/ayouubB1212/Smart-Bin01-/actions/workflows/tests.yml/badge.svg"></a>
</p>

![A roll of tape fools the old code; the new code only accepts the bottle](media/smart_bin_demo.gif)

*The hackathon video, replayed through both firmwares. Real: the video (with the boxes drawn on it in June 2025), the model scores and the Arduino code. Simulated: the Arduino board, its sensors, and the bottle that falls into the bin. The number on the box is from June 2025; the bar is the same video scored again in December 2026, so they can differ.*

**En bref (FR) :** poubelle intelligente qui détecte les bouteilles en plastique. Un YOLO11n entraîné sur nos photos envoie son score de confiance à un Arduino, qui n'ouvre la porte qu'à partir de 70 %, et seulement si les capteurs sont d'accord. La chaîne complète est testée en simulation, pas encore sur la vraie poubelle.

## The problem

The hackathon prototype had two halves that did not talk to each other: a camera model and an Arduino with sensors. An ultrasonic sensor only knows that *something* is there, so a roll of tape could start the motor. The camera was not perfect either: it called the tape a bottle, but with low confidence.

**The fix:** use that confidence as a condition inside the Arduino code.

| On the demo video | Highest confidence | Old code (sensors only) | New code (camera + sensors) |
|---|---|---|---|
| Roll of tape | 55 % | motor runs, then door opens | stays closed |
| Plastic bottle | 91 % | motor runs, door stays closed * | door opens, then motor runs |

![Confidence over time, and what each firmware does](results/tape_vs_bottle.png)

\* Only because our script gives both objects the same weight: the old code opens again only for a different weight.

The distance and weight values are scripted, because the video has no sensor data. In the script, the bottle leaves the entry 1 second after the door opens.

## How it works

```mermaid
flowchart LR
    A[Camera] --> B[YOLO11n]
    B -->|confidence per frame| C{5 frames in a row<br>at 70 % or more?}
    C -->|serial: B87:13| D{Arduino checks}
    S[Entry distance<br>Weight<br>Bin level] --> D
    D -->|all OK| E[Open door]
    E -->|entry empty for 1 s| G[Close door, then crush]
    G -->|something comes back| E
    E -->|something stays 10 s| H[Door stays open,<br>motor off]
    H -->|entry empty for 1 s| I[Close door,<br>do not crush]
    D -->|one says no| F[Stay closed<br>and say why on the LCD]
```

The Arduino has the last word. Three of its checks, in [the sketch](firmware/SmartBin_Vision/SmartBin_Vision.ino):

```cpp
if (confidence < MIN_CONFIDENCE)       { refuse("LOW",    "Not a bottle"); return; }
if (sameObject)                        { refuse("SAME",   "Clear the entry"); return; }
if (level <= FULL_CM)                  { refuse("FULL",   "Bin full");     return; }
```

**Checked messages.** The PC sends `B87:13`: 87 % sure, and 87 + 13 = 100. If one character is changed or lost, the Arduino refuses the message.

**Crusher safety.** The door stays open while something is at the entry. The crusher starts only when the entry has been empty for 1 second and the door has had 0.5 second to close. If something comes back, the motor stops first, then the door opens. An entry sensor that does not answer counts as a hand, so the motor stops too. (On real wiring, a cut cable can give other values: to be measured.) If something stays there for 10 seconds, it may be a hand: the door stays open, the motor stays off, and the screen says "Take it back". The door closes only when the entry is empty, and nothing is crushed.

This is not enough for a real machine: it trusts one distance sensor and software. A real bin also needs a switch on the door that cuts the motor power.

## The model

**YOLO11n**, fine-tuned for 50 epochs on Google Colab (June 23, 2025), on photos taken by the team. The copy of the dataset that we still have holds 410 photos: 287 for training (861 images with augmentation), 82 for validation and 41 for test. Its labels have one class name and the model has two (`bottle` and `plastic-bottles`; the bin uses only the second), so this copy is not exactly the one used for training.

| Split | Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|---|
| Validation (saved in the model file) | 0.999 | 1.000 | 0.995 | 0.982 |

Sources: [model file](results/model_info.json), [photo counts](notes/dataset_audit_verified.json). There is no test score here, because the output of our test run was not saved.

**Read these scores with care.** The photos are private, so you cannot check this here: they were all taken on one day, June 11, 2025, some validation photos within seconds of training photos. The scores do not show how the model behaves in a new place. The tape in the video does: a new object still gets up to 55 %, and 84.5 % when the picture is too bright.

## Is 70 % the right threshold?

The demo video was tested in 8 versions (as filmed, darker, blurred...), all with the same YOLO11n. Then 95 settings were tried with the real gate code. A version is good if the bottle is accepted **and** the tape is refused.

![Number of good versions for each threshold and number of frames](results/threshold_study.png)

**At 70 % and 5 frames, only 4 of 8 versions are good. The best settings give 5 of 8.**

| Version of the video | Highest score before the bottle | Highest score with the bottle | At 70 %, 5 frames |
|---|---|---|---|
| As filmed | 55 % | 91 % | good |
| Dark | 47 % | 88 % | good |
| Tilted 30° | 26 % | 88 % | good |
| Mirror | 39 % | 91 % | good |
| Moving blur | 50 % * | 72 % | bottle refused |
| Twice as far | 22 % | 47 % | bottle refused |
| Grainy | 9 % | 20 % | bottle refused |
| Too bright | **84.5 %** | 43.5 % | **tape accepted**, bottle refused |

\* In the blurred version this is the laptop at the edge of the picture, not the tape (seen by looking at the boxes; their positions are not saved). The code takes the best box anywhere, so the camera must see only the entry.

- No threshold can repair the "too bright" version: the tape scores higher than the bottle. The model needs better training photos.
- The bin keeps 70 %. A lower threshold wins one version, but choosing it on this video would be tuning on the test.
- It is still **one video**, with one tape and one bottle, and the boxes drawn in June 2025 are visible to the model.
- The video repeats its pictures: 69 different ones in 757 frames. So here "5 frames in a row" is often one picture seen 5 times. Without the repeated pictures, 70 % is still good for 4 of 8 and the best is still 5 of 8, but at 5 frames the best thresholds move from 55-65 % to 40-50 %. This video cannot choose the threshold.

Sources: [scores](results/stress_confidence.csv), [settings](results/threshold_study.csv), [different pictures](results/different_pictures.csv).

## Try it

You need Python 3.10+ and `g++`. No Arduino, no camera, no model file. Most of the tests run the real Arduino code on a PC.

```bash
pip install matplotlib
python simulation/run_demo.py          # replays the video through both firmwares
python simulation/choose_threshold.py  # the threshold study, from the saved scores
python -m unittest discover -v         # 42 tests, 30 of them on the real Arduino code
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
| Crusher rollers | **3D design only**, never tested |
| Crusher stops when a hand comes back | done **in simulation**, December 2026 |
| Camera + Arduino together on the real bin | **not tested yet** |
| Weight sensor | a potentiometer stands in for it |

## Next steps

1. Photos in new places, with tape, cans and glass as "not a bottle" examples.
2. Choose the threshold on those photos, not on one video.
3. Test the full chain on real hardware, first with the motor disconnected.

## Repository map

| Folder | Content |
|---|---|
| [`firmware/`](firmware/) | `SmartBin_Controller` (hackathon original) and `SmartBin_Vision` (new) |
| [`integration/`](integration/) | the confidence gate, the serial link and the live program |
| [`simulation/`](simulation/) | runs the real `.ino` files on a PC, with a virtual clock; threshold study |
| [`vision/`](vision/) | training, inference and dataset checks |
| [`tests/`](tests/), [`results/`](results/) | tests, scores per video frame, charts |
| [`docs/`](docs/), [`notes/`](notes/) | description of the hackathon slides, failure analysis, hardware notes |
| [`notebooks/`](notebooks/) | a separate YOLOv8m experiment, not the training run of this model |

## Team and data

Made by **Team QUARTZ**, students at École Nationale Polytechnique d'Oran (ENPO), Algeria. The work of December 2026 (camera to Arduino link, simulation, tests, threshold study) was added by Ayoub ANANI, written with an AI assistant (Claude).

The photos are private and are not shared here ([why](data/README_PRIVATE.txt)). To retrain with your own copy in `data/dataset/`:

```bash
python vision/train.py --dataset-root data/dataset --epochs 50
```
