"""Copy the 25 approved images into train/val, write sources.csv and data.yaml, make grid views."""
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

project, grid_dir = Path(sys.argv[1]), Path(sys.argv[2])
cand, ds = project / "candidates", project / "dataset"
grid_dir.mkdir(parents=True, exist_ok=True)
index = {r["num"]: r for r in json.loads((cand / "candidates.json").read_text(encoding="utf-8"))}

TRAIN_POS = "C02 C06 C09 C10 C11 C15 C16 C17 C19 C21 C23 C26 C36 C37 C38 C05".split()
VAL_POS = "C01 C13 C22 C25".split()
plan = [(n, "train") for n in TRAIN_POS] + [(n, "val") for n in VAL_POS]
plan = [(n, s, f"pos_{i:02d}") for i, (n, s) in enumerate(plan, 1)]
negs = [(n, "train") for n in "C28 C31 C33 C34".split()] + [("C35", "val")]
plan += [(n, s, f"neg_{i:02d}") for i, (n, s) in enumerate(negs, 1)]
assert len(plan) == 25

# Two objects on the right of this photo could not be identified, so that side is cut off.
CROPS = {"pos_07": (0, 0, 1100, 721)}  # left, top, right, bottom in pixels

font = ImageFont.load_default(size=16)
rows, seen = [], {}
for num, split, name in plan:
    src, dst = cand / f"{num}.jpg", ds / "images" / split / f"{name}.jpg"
    data = src.read_bytes()
    if name in CROPS:
        with Image.open(src) as im:
            uncropped = im.size
            buffer = io.BytesIO()
            im.convert("RGB").crop(CROPS[name]).save(buffer, "JPEG", quality=95, subsampling=0)
        data = buffer.getvalue()
    if dst.exists() and dst.read_bytes() != data:
        raise SystemExit(f"{dst} already exists with different content")
    dst.write_bytes(data)
    digest = hashlib.sha256(dst.read_bytes()).hexdigest()
    assert digest not in seen, f"duplicate image: {name} and {seen[digest]}"
    seen[digest] = name
    r = index[num]
    with Image.open(dst) as im:
        orientation = im.getexif().get(274, 1)
        rgb = im.convert("RGB")
    changes = f"Resized from {r['w']}x{r['h']}" if (r["w"], r["h"]) != rgb.size else "None"
    if name in CROPS:
        changes += f" to {uncropped[0]}x{uncropped[1]}; right side cropped to {rgb.width}x{rgb.height}"
    rows.append({
        "file": f"images/{split}/{name}.jpg", "candidate_id": num, "title": r["title"],
        "author": r["author"], "license": r["license"], "license_url": r["license_url"],
        "source_page": r["page_url"],
        "changes": changes,
    })
    print(name, num, split, rgb.size, "EXIF orientation", orientation)
    if name.startswith("neg"):
        continue
    draw = ImageDraw.Draw(rgb)
    for x in range(0, rgb.width, 100):
        draw.line((x, 0, x, rgb.height), fill=(0, 255, 255), width=1)
        for y in range(0, rgb.height, 400):
            draw.text((x + 2, y + 2), str(x), fill="yellow", font=font, stroke_width=2, stroke_fill="black")
    for y in range(0, rgb.height, 100):
        draw.line((0, y, rgb.width, y), fill=(0, 255, 255), width=1)
        for x in range(0, rgb.width, 400):
            draw.text((x + 2, y + 18), str(y), fill="lime", font=font, stroke_width=2, stroke_fill="black")
    rgb.save(grid_dir / f"{name}.jpg", quality=90)

with open(ds / "sources.csv", "w", newline="", encoding="utf-8-sig") as fh:
    writer = csv.DictWriter(fh, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
(ds / "data.yaml").write_text(
    "# YOLO dataset definition. Paths are relative to this file's folder.\n"
    "train: images/train\nval: images/val\n\nnames:\n  0: gas_cylinder\n", encoding="utf-8")
missing = [r["file"] for r in rows if not (r["author"] and r["license"] and r["source_page"])]
print("rows", len(rows), "| missing attribution:", missing or "none")
