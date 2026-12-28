# Gas Cylinder Detection: Prototype Dataset

A small, carefully checked dataset for detecting **pressurized gas cylinders** in mixed waste and cluttered industrial scenes, plus a script that validates it automatically.

**Why it matters:** a gas cylinder that reaches a waste incinerator can explode. The long-term goal is a camera system that spots cylinders in the waste bunker first. This project is the first step: the data, the labeling rules and the quality checks. It does not include a trained model.

## At a glance

| Split | Images | With cylinders | Negatives | Boxes |
|---|---|---|---|---|
| Train | 20 | 16 | 4 | 44 |
| Validation | 5 | 4 | 1 | 8 |
| **Total** | **25** | **20** | **5** | **52** |

One class: `0 = gas_cylinder`, which includes fire extinguishers. Labels are in YOLO format.

## Quick start

Run these commands from this folder.

**With Docker** (PowerShell, macOS or Linux):

```
docker build -t gas-cylinder-validator .
docker run --rm -v "${PWD}/dataset:/data:ro" gas-cylinder-validator
```

**With Python 3.11** (ideally in a virtual environment):

```
pip install -r requirements.txt
python validate_dataset.py
```

The last line of the report should be `RESULT: PASSED (0 errors, 0 warnings)`.

## What is in this folder

| Path | Purpose |
|---|---|
| `dataset/images`, `dataset/labels` | Images and YOLO labels, split into `train` and `val` |
| `dataset/data.yaml` | Dataset definition for YOLO training |
| `dataset/sources.csv` | Author, license and source link of every image |
| `LABELING_GUIDELINES.md` | One-page rules for annotators |
| `validate_dataset.py` | Dataset checks and summary report |
| [`review/index.html`](review/index.html) | Every image with its boxes drawn, for visual review |
| `tools/build_review.py` | Rebuilds the review page after label changes |
| `tools/dataset_creation/` | Historical record of how the images were collected and labeled. Not needed to use the dataset, and script 5 **overwrites all labels** |
| `tests/` | Automated tests covering validator behavior, error handling and the review page |
| `NEXT_STEPS.md` | Ideas for the detection model that could follow |

## What the validator checks

| Result | Checks |
|---|---|
| **Error** (must be fixed) | Missing image or label file, corrupt image, malformed line, unknown class, coordinates outside [0, 1], zero or negative box size, box past the image edge, same image in both train and val |
| **Warning** (should be looked at) | Box under 10 px on its shorter side, duplicate or nearly identical boxes, duplicate image within a split |

The summary counts each image once: **positive** (at least one valid box), **negative** (empty label file), **invalid** (label file without a valid box) or **unlabeled** (no label file).

Two different duplicate checks are used. Duplicate **images** are found by comparing exact pixels, so a cropped or recompressed copy is not detected. Duplicate **boxes** are found by how much they overlap (95% or more).

Useful options: `--json report.json` saves the report, `--strict` also fails on warnings, and `--help` lists the rest. The exit code is 0 when the dataset passes and 1 when it fails, so the script can run unattended. The included GitHub Actions workflow is set up to run the tests and the validator, in strict mode, on every push.

Run the tests with `python -m unittest discover tests`. They cover every check above, the size limit, the image counts, invalid options and the review page.

## How the dataset was made

1. **Collected** 40 openly licensed candidates from Wikimedia Commons and selected 25. Rejected images were mostly too crowded to label reliably, or showed fixed tanks.
2. **Split** 80/20, with negatives in both sets. Photos by the same author stay in the same set (`pos_04` and `pos_05`, `pos_03` and `pos_09`, `pos_17` and `neg_05`), so validation is not artificially easy.
3. **Labeled** with AI assistance: an AI assistant estimated each box using a pixel grid, following the guidelines, then checked and corrected the boxes drawn on the images. No detection model was used. A person then reviewed all 25 images. The two photos they questioned were corrected afterwards: one box was tightened (`pos_01`) and one photo was cropped (`pos_07`).
4. **Validated** with `validate_dataset.py`.

### Variety in the images

| Criterion | Examples |
|---|---|
| Waste, scrap or debris around the cylinder | `pos_01` (landfill), `pos_07` (cluttered yard), `pos_17` (scrap metal), `pos_20` (floodwater) |
| Large in the frame | `pos_03`, `pos_10`, `pos_11` (37 to 42% of the image) |
| Small in the frame | `pos_02`, `pos_05`, `pos_15`, `pos_20` (at least one box under 1.5% of the image) |
| Lying or tilted | `pos_01`, `pos_04`, `pos_10`, `pos_13`, `pos_17`, `pos_18`, `pos_20` |
| Partly hidden | `pos_01`, `pos_02` (buried), `pos_05` (behind others), `pos_16` (behind a rail) |
| Cut off by the image edge | `pos_01`, `pos_14` |
| Damaged or heavily worn | `pos_01`, `pos_16`, `pos_18` |
| Fire extinguishers | `pos_10`, `pos_11`, `pos_19` |
| Negatives with lookalike shapes | `neg_01` (round steel bars), `neg_02` (round baskets), `neg_05` (jerrycan in a scrap pile) |
| Other negatives | `neg_03` (rubble), `neg_04` (scrap metal heap) |

**Gaps:** no real bunker, no night scenes, little dust or motion blur, and no negative with pipes or drums mixed into waste.

### Key decisions

| Decision | Reason |
|---|---|
| Fire extinguishers count as cylinders | They are pressurized and dangerous in an incinerator too |
| Aerosol cans do not count | They are small, thin-walled and would blur the class definition |
| Only the visible part is boxed | Guessing hidden edges makes labels inconsistent |
| Negatives have empty label files | "No cylinder" can be told apart from "not labeled yet" |

## Known limits

- **Too small to train a useful detector.** With 5 validation images, any accuracy score would be mostly noise. The dataset demonstrates the process.
- **Few real waste scenes.** Public photos of cylinders in waste are rare, so some images are clean, simple shots. None come from a real waste bunker.
- **A few labels are judgment calls:** `pos_01` box 6 (mostly buried), `pos_05` box 10 (about 20% visible) and `pos_10` box 2 (small bottle attached to a wheeled extinguisher).
- **One photo was cropped:** the right side of `pos_07` showed two dark, round objects that could not be identified. That part was cut off instead of guessing their label.
- **The validator checks files, not meaning.** It cannot tell whether a box is in the right place or a cylinder was missed. That needs a person and the review page. After changing labels, rebuild the page with `python tools/build_review.py`.

## Next steps

1. **Grow the dataset** with real bunker footage and more lookalikes, using the same rules.
2. **Train a baseline** by fine-tuning a pretrained YOLO model.
3. **Group its errors by cause**, then fix the largest group first, giving missed cylinders extra weight.

None of this has been built yet. [NEXT_STEPS.md](NEXT_STEPS.md) lists possible machine learning improvements for each type of error.

## Image licenses

Each image keeps its own license: public domain, CC0, CC BY or CC BY-SA. See `dataset/sources.csv` for credits and links. Images were resized to at most 1280 px wide, and `pos_07` was also cropped. Check the attribution and share-alike terms before redistributing or using them commercially.
