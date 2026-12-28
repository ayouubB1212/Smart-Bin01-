# Experiment notes and evidence boundaries

The source archive contains a YOLO-format **plastic-bottles** dataset with 984 images (861 train, 82 validation, 41 test) and 1 object class.

### Evidence retained
- The Roboflow export records EXIF correction, 256 × 256 resizing, horizontal flips, changes in exposure, blur and noise.
- An archived notebook calls Ultralytics \`YOLO("yolov8m.pt")\` and \`train(... epochs=50, imgsz=640, batch=16)\`.
- The trained **YOLO11n** checkpoint (`best.pt`, June 23, 2025, 50 epochs, 640 px, batch 16) was recovered in December 2026. It is the file loaded by the live-detection script of June 24, 2025. The YOLOv8m notebook is a separate experiment.
- Some notebook cells reload **generic YOLOv8m COCO weights**, so downstream predictions cannot prove custom bottle-detection performance.
- Results of the recovered checkpoint are in the README and in `results/model_info.json`. It has two class names, `bottle` and `plastic-bottles`.

### Dataset integrity audit
An earlier audit of the original data reported 984 images and no malformed YOLO labels under its initial format/range checks; no overlap was detected between source-identifiers across the three data splits. This does **not** prove full absence of near-duplicates or image/content leakage. More stringent auditing can uncover extra issues.

### Not established
Precision, recall, mAP or latency on photos from new places; on-device inference; the camera→Arduino interface on real hardware (it works in simulation); individually attributable team contributions.

### Reproducible future evaluation
Record weights, hardware, software versions, seed, data source/version and class mapping. Use held-out test images and a checkpoint trained on the **plastic-bottles** class. Report precision, recall, mAP@0.5, mAP@0.5:0.95, runtime and failure examples. Do not confuse generic COCO predictions with custom model evaluation.
