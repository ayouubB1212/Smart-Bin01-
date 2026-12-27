# EcoRecycle system architecture and evidence boundaries

The original ENPO Oran Team QUARTZ presentation brings several disciplines together. They are at **different levels of implementation maturity**.

## Computer vision — archived experiments and demo

Single-class plastic-bottle detection, an annotated dataset and a short video of predictions. The trained model is a YOLO11n, as in the slideshow. The preserved notebook is a separate YOLOv8m experiment. Scores and their limits are in the README.

## Embedded electronics — code available

The Arduino sketch uses two ultrasonic sensors, a door servo, a motor-control output, a potentiometer as a **simulated weight** and a 16×2 I²C LCD. The hackathon firmware does not read model predictions. A second firmware, `SmartBin_Vision`, was added in December 2026: it does, and it has been tested in simulation only.

## Mechanical system — CAD concept

Presentation sketches/animations show a proposed motorized twin-roller bottle-compression mechanism. CAD animation demonstrates design intent; measured power, throughput and volume-reduction performance were not supplied.

## Power and connected features — proposal

Solar/battery sizing and EcoRecycle Oran app mockups (QR, collection rewards, location, status) are **design concepts**. They are not presented here as a tested commercial battery system or working app/backend.

## What a meaningful next iteration would test

- Report precision/recall/mAP and false positives from a genuinely held-out test set.
- Run the new camera-to-Arduino link on the real bin, with a timeout if the camera stops.
- Test physical actuation and failure modes on actual wiring and hardware.
- Attribute responsibilities to teammates and clear permissions for public media release.
