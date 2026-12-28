# Labeling Guidelines: Gas Cylinders

**Goal:** find pressurized containers in mixed waste before they reach an incinerator. A missed cylinder is far worse than a false alarm, so check every image twice.

**Class:** there is only one, `0 = gas_cylinder`.

## 1. What counts?

A **rigid, portable container built to store or transport gas under pressure**. Judge it by its shape and type. Ignore what a photo cannot show, such as wall thickness, contents or whether it is empty.

| Label it | Do not label it |
|---|---|
| Propane, butane and LPG cylinders | Aerosol cans and disposable camping gas cartridges |
| Oxygen, acetylene, CO2 and other industrial cylinders | Drums, barrels, buckets and jerrycans |
| Fire extinguishers | Pipes, tubes and rollers |
| Diving, medical and helium cylinders | Large fixed storage tanks and tanker trucks |

Condition does not matter: label cylinders that are rusty, dented, dirty, unpainted or missing a valve.

## 2. How to draw the box

- Draw the **tightest box** around the **visible** part of the cylinder.
- **Include** parts fixed to it: valve, handle, protective collar and foot ring.
- **Exclude** hoses, detachable regulators, trolleys, straps and shadows.
- Draw **one box per cylinder**, never one box around a group. Boxes may overlap.

## 3. Difficult cases

| Case | Rule |
|---|---|
| **Occluded** | Label if it is clearly a cylinder and roughly **20% or more** is visible. The 20% is an estimate, not a measurement. Do not guess the hidden part. |
| **Split by an object in front** | Use one box covering all visible parts. |
| **Attached to a larger cylinder** | Give it its own box if it is clearly a separate cylinder, for example with its own neck and valve. |
| **Cut off by the image edge** | Same 20% rule. The box stops at the image edge. |
| **Distant or small** | Label if the box's shorter side is at least **10 pixels** in the image file stored in `dataset/images` and it is clearly a cylinder. |
| **Blurry or dark** | Label if you can recognize it without guessing. |
| **Burst or torn open** | Label it if it still has its cylinder shape. Ignore pieces torn or flattened into sheet metal. |
| **Not sure** | Do not guess. Ask a second person. If it stays unclear, crop it out or replace the image. |

## 4. What to ignore

Drawings, signs, logos, reflections and screens showing cylinders, and loose parts such as a valve or cap on its own.

## 5. Negative images

A negative image contains **no cylinders at all**, not even one too small or hidden to label. It still needs a label file, which must be **empty**. A missing file means "not labeled yet".

## 6. File format

Each image has a `.txt` file with the same name, with one line per cylinder:

```text
<class_id> <x_center> <y_center> <width> <height>
0 0.512500 0.430000 0.120000 0.345000
```

Positions and sizes are fractions of the image width and height, from 0 to 1.

## 7. Final check

- [ ] Every cylinder that meets the rules has exactly one box
- [ ] Every box is tight and covers only the visible part
- [ ] No lookalikes are labeled (drums, pipes, aerosol cans)
- [ ] `validate_dataset.py` reports no errors. It checks format and geometry only, so the three points above need a person
