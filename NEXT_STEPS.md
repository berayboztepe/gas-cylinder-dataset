# Next Steps: Toward a Detection Model

These are proposals. None of them has been built or tested yet.

## Roadmap

1. **Grow the dataset** with the same rules, especially real bunker footage and lookalikes such as pipes and drums. Split it by delivery and day, so near-identical frames never end up in both train and test.
2. **Train a baseline** by fine-tuning a pretrained YOLO model. Pretraining matters because labeled cylinder images are scarce.
3. **Analyze the errors** and group them by cause. Missed cylinders count more than false alarms.
4. **Fix the largest group first**, one change at a time, using the table below.

## Possible machine learning improvements

| If the baseline... | Try |
|---|---|
| Mistakes pipes or drums for cylinders | **Hard negative mining:** retrain on the false alarms. If that is not enough, add a **second-stage CNN** that checks each detected crop |
| Misses small or distant cylinders | Higher input resolution, training on image tiles, an extra detection head for small objects (P2) |
| Misses partly hidden cylinders | Occlusion augmentation (cutout, copy-paste), or a segmentation model |
| Misses rare or unusual cylinders | **Synthetic images:** use a diffusion or flow model to inpaint cylinders into real waste scenes |
| Struggles with dust, blur or low light | Train with these effects simulated, or add a thermal or depth camera |
| Flickers between video frames | Object tracking, or a model that combines several frames |
| Works in tests but not on site | Self-supervised pretraining on unlabeled site video, pseudo-labels checked by people |
| Gives unreliable confidence scores | Confidence calibration, then a threshold chosen for the required recall |

**First three to try:** hard negative mining, higher resolution, and synthetic images of rare cases. To save labeling time, **active learning** can pick the images the model is least sure about for people to label first.

## Approaches to treat with caution

- **Second-stage CNN:** it can only reject false alarms. It cannot recover a cylinder that YOLO never detected, so YOLO should run at a low confidence threshold in front of it.
- **Generative denoising of the live camera:** it could erase a real cylinder or invent one. Generative models are safer for creating training data.
- **Anomaly detection with a VAE:** mixed waste always looks different, so harmless items would also be flagged.

## How to judge an improvement

Keep a change only if it finds more cylinders in **real** test images at the same false alarm rate. Synthetic images belong in the training set only. A cylinder that is fully buried or inside a closed bag cannot be seen by any camera model, so the system should add to existing safety checks, not replace them.
