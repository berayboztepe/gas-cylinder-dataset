# How the dataset was created

These are the working scripts used to collect the images and write the labels. They are kept as a record. You do **not** need them to use or validate the dataset.

| Script | What it does |
|---|---|
| `1_search_commons.py` | Searches Wikimedia Commons by keyword and keeps openly licensed JPEGs. Saves metadata only, no images |
| `2_browse_commons.py` | Adds images from Commons categories, because keyword search was rate-limited |
| `3_fetch_candidates.py` | Downloads the chosen images (at most 40, 1280 px wide) and makes numbered overview sheets |
| `4_organize.py` | Copies the 25 selected images into `train` and `val`, writes `sources.csv` and `data.yaml`, and creates copies with a pixel grid |
| `5_write_labels.py` | Converts pixel boxes to YOLO format, writes the label files and draws the boxes for checking |

**How the boxes were made:** no detection model was used. An AI assistant looked at each image with a pixel grid on it and estimated the corners of every cylinder as `(x1, y1, x2, y2)`. Those numbers are the `BOXES` table in script 5. The boxes were then drawn on the images, checked and corrected.

## Running them

Run from the `gas-cylinder-dataset` folder:

```
python tools/dataset_creation/1_search_commons.py found.json
python tools/dataset_creation/2_browse_commons.py found.json "pos:Gas cylinders" "neg:Scrap metal"
python tools/dataset_creation/3_fetch_candidates.py found.json candidates 41573966 97087292
python tools/dataset_creation/4_organize.py . grid
python tools/dataset_creation/5_write_labels.py dataset checks
```

- In script 2, `pos:` marks a category expected to show cylinders and `neg:` one that should not.
- In script 3, the numbers are image ids from `found.json`.
- Script 4 needs the original `candidates` folder, which is not stored in Git.

**Warning:** script 5 overwrites every label file with the values in its `BOXES` table, so corrections made in a labeling tool would be lost. Script 4 rewrites `sources.csv` and `data.yaml`. To change labels now, edit the label files directly, then run `tools/build_review.py` and `validate_dataset.py`.

Search results on Wikimedia Commons change over time, so scripts 1 and 2 may not return the same list again.
