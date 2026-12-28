"""Validate a YOLO object detection dataset and print a summary report.

Expected layout:
    dataset/
        images/train/*.jpg   images/val/*.jpg
        labels/train/*.txt   labels/val/*.txt

Each label line is: <class_id> <x_center> <y_center> <width> <height>
with the four box values normalized to [0, 1]. An image without objects needs
an EMPTY label file; a missing label file is an error.

ERROR   = the data is broken and must be fixed.
WARNING = the data is usable but looks suspicious and should be checked.

Usage:
    python validate_dataset.py                    # checks ./dataset next to this script
    python validate_dataset.py path/to/dataset --json report.json

Exit code: 0 = no errors, 1 = errors found (or warnings with --strict), 2 = wrong usage.
Requires: Pillow
"""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

from PIL import Image

SPLITS = ("train", "val")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
EDGE_TOLERANCE = 1e-5  # allows for values rounded to 6 decimals
PIXEL_TOLERANCE = 0.01  # same reason: a 10 px box may be stored as 9.99936 px


class Report:
    """Collects problems and per-split counts.

    Every image with a label file is counted once: positive (at least one valid box),
    negative (empty label file) or invalid (label file without a single valid box).
    Images without a label file are counted as unlabeled.
    """

    def __init__(self):
        self.issues = []
        self.splits = {
            split: {"images": 0, "boxes": 0, "positive": 0, "negative": 0, "invalid": 0, "unlabeled": 0}
            for split in SPLITS
        }

    def error(self, check, where, message):
        self.issues.append({"level": "ERROR", "check": check, "where": where, "message": message})

    def warning(self, check, where, message):
        self.issues.append({"level": "WARNING", "check": check, "where": where, "message": message})

    def count(self, level):
        return sum(issue["level"] == level for issue in self.issues)

    def total(self, key):
        return sum(counts[key] for counts in self.splits.values())


def read_image(path):
    """Fully decode an image. Returns (width, height, pixel_hash); raises if it is corrupt."""
    with Image.open(path) as image:
        image.verify()  # checks the file structure
    with Image.open(path) as image:  # verify() leaves the image unusable, so reopen it
        pixels = image.convert("RGB")  # decodes every pixel, so truncated files fail here
    digest = hashlib.sha256(f"{pixels.size}".encode() + pixels.tobytes()).hexdigest()
    return pixels.width, pixels.height, digest


def box_edges(box):
    """Return the (left, top, right, bottom) edges of a (class_id, x, y, w, h) box."""
    _, x, y, w, h = box
    return x - w / 2, y - h / 2, x + w / 2, y + h / 2


def parse_line(line, num_classes):
    """Parse one label line. Returns (class_id, x, y, w, h) or raises ValueError(check, message)."""
    fields = line.split()
    if len(fields) != 5:
        raise ValueError("label-format", f"expected 5 values, found {len(fields)}")
    try:
        class_id = int(fields[0])
    except ValueError:
        raise ValueError("class-id", f"class id '{fields[0]}' is not a whole number") from None
    if not 0 <= class_id < num_classes:
        raise ValueError("class-id", f"class id {class_id} is not in 0..{num_classes - 1}")
    try:
        x, y, w, h = (float(field) for field in fields[1:])
    except ValueError:
        raise ValueError("label-format", "box values must be numbers") from None

    for name, value in (("x_center", x), ("y_center", y), ("width", w), ("height", h)):
        if not math.isfinite(value):
            raise ValueError("coordinate-range", f"{name} is not a finite number")
    if w <= 0 or h <= 0:
        raise ValueError("box-size", f"width and height must be positive (got {w:g} x {h:g})")
    for name, value in (("x_center", x), ("y_center", y), ("width", w), ("height", h)):
        if not 0 <= value <= 1:
            raise ValueError("coordinate-range", f"{name}={value:g} is outside [0, 1]")
    left, top, right, bottom = edges = box_edges((class_id, x, y, w, h))
    if (right - left) * (bottom - top) <= 0:  # positive on paper, but too small to compute with
        raise ValueError("box-size", f"box is too small to have an area (got {w:g} x {h:g})")
    if min(edges) < -EDGE_TOLERANCE or max(edges) > 1 + EDGE_TOLERANCE:
        raise ValueError("box-outside-image", "box extends past the image edge")
    return class_id, x, y, w, h


def overlap(a, b):
    """Intersection over union (IoU) of two boxes: 1.0 means identical, 0.0 means no overlap."""
    a_left, a_top, a_right, a_bottom = box_edges(a)
    b_left, b_top, b_right, b_bottom = box_edges(b)
    inter_w = min(a_right, b_right) - max(a_left, b_left)
    inter_h = min(a_bottom, b_bottom) - max(a_top, b_top)
    if inter_w <= 0 or inter_h <= 0:
        return 0.0
    inter = inter_w * inter_h
    area_a = (a_right - a_left) * (a_bottom - a_top)
    area_b = (b_right - b_left) * (b_bottom - b_top)
    return inter / (area_a + area_b - inter)


def check_label(path, where, image_size, options, report, counts):
    """Check every line of one label file and update the counts."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        report.error("label-format", where, f"cannot read label file: {exc}")
        counts["invalid"] += 1
        return
    lines = [(number, line) for number, line in enumerate(lines, 1) if line.strip()]
    boxes = []
    for number, line in lines:
        here = f"{where}:{number}"
        try:
            box = parse_line(line, options.num_classes)
        except ValueError as exc:
            report.error(exc.args[0], here, exc.args[1])
            continue
        counts["boxes"] += 1

        if image_size:
            width_px, height_px = box[3] * image_size[0], box[4] * image_size[1]
            if min(width_px, height_px) < options.min_box_px - PIXEL_TOLERANCE:
                report.warning("tiny-box", here, f"box is only {width_px:.1f} x {height_px:.1f} px")
        for other_number, other in boxes:
            iou = overlap(box, other)
            if box[0] == other[0] and iou >= options.duplicate_iou:
                report.warning("duplicate-box", here,
                               f"almost identical to line {other_number} (overlap {iou:.0%})")
        boxes.append((number, box))
    counts["positive" if boxes else "invalid" if lines else "negative"] += 1


def list_files(folder, extensions):
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in extensions)


def validate(root, options):
    """Run every check on the dataset folder and return a Report."""
    report = Report()
    seen_images = {}  # pixel hash -> (split, name) of the first image with those pixels

    for split in SPLITS:
        counts = report.splits[split]
        image_dir, label_dir = root / "images" / split, root / "labels" / split
        missing = [d for d in (image_dir, label_dir) if not d.is_dir()]
        for folder in missing:
            report.error("missing-folder", folder.relative_to(root).as_posix(), "folder does not exist")
        if missing:
            continue

        images = list_files(image_dir, IMAGE_EXTENSIONS)
        labels = {}
        for path in list_files(label_dir, {".txt"}):
            if path.stem in labels:  # a.txt and a.TXT can coexist on Linux
                report.error("name-conflict", f"labels/{split}/{path.name}",
                             f"same name as {labels[path.stem].name}, only that file is checked")
            else:
                labels[path.stem] = path
        counts["images"] = len(images)
        if not images:
            report.error("empty-split", f"images/{split}", "no images found")

        stems = {}
        for image_path in images:
            where = f"images/{split}/{image_path.name}"
            if image_path.stem in stems:
                report.error("name-conflict", where, f"shares its label file with {stems[image_path.stem]}")
            stems[image_path.stem] = image_path.name

            size = None
            try:
                width, height, digest = read_image(image_path)
                size = (width, height)
            except Exception as exc:  # Pillow raises many types for damaged files
                report.error("corrupt-image", where, f"cannot decode image: {exc}")
            else:
                if digest not in seen_images:
                    seen_images[digest] = (split, where)
                elif seen_images[digest][0] != split:
                    report.error("train-val-leak", where, f"same image as {seen_images[digest][1]}")
                else:
                    report.warning("duplicate-image", where, f"same image as {seen_images[digest][1]}")

            label_path = labels.get(image_path.stem)
            if label_path is None:
                counts["unlabeled"] += 1
                report.error("missing-label", where, "no label file (negatives need an empty one)")
            else:
                check_label(label_path, f"labels/{split}/{label_path.name}", size, options, report, counts)

        for stem, label_path in labels.items():
            if stem not in stems:
                report.error("missing-image", f"labels/{split}/{label_path.name}", "no matching image")
    return report


def print_report(root, report):
    print("DATASET VALIDATION REPORT")
    print(f"Dataset: {root}\n")
    columns = ("images", "boxes", "positive", "negative", "invalid", "unlabeled")
    print(f"{'Split':<8}" + "".join(f"{name.capitalize():>11}" for name in columns))
    for split, counts in report.splits.items():
        print(f"{split:<8}" + "".join(f"{counts[name]:>11}" for name in columns))
    print(f"{'TOTAL':<8}" + "".join(f"{report.total(name):>11}" for name in columns))

    images = report.total("images")
    if images:
        shares = ", ".join(f"{s} {c['images'] / images:.0%}" for s, c in report.splits.items())
        print(f"\nSplit of images: {shares}")

    for level in ("ERROR", "WARNING"):
        issues = [issue for issue in report.issues if issue["level"] == level]
        print(f"\n{level}S: {len(issues)}")
        for issue in issues:
            print(f"  [{issue['check']}] {issue['where']}: {issue['message']}")


def positive_int(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return value


def pixel_size(text):
    value = float(text)
    if not (math.isfinite(value) and value >= 0):
        raise argparse.ArgumentTypeError("must be a finite number, 0 or more")
    return value


def iou_threshold(text):
    value = float(text)
    if not 0 < value <= 1:
        raise argparse.ArgumentTypeError("must be above 0 and at most 1")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate a YOLO object detection dataset.")
    parser.add_argument("dataset", nargs="?", type=Path, default=Path(__file__).resolve().parent / "dataset",
                        help="dataset folder (default: 'dataset' next to this script)")
    parser.add_argument("--num-classes", type=positive_int, default=1, help="number of classes (default: 1)")
    parser.add_argument("--min-box-px", type=pixel_size, default=10,
                        help="warn if a box's shorter side is below this many pixels, 0 = off (default: 10)")
    parser.add_argument("--duplicate-iou", type=iou_threshold, default=0.95,
                        help="warn if two boxes overlap at least this much, 0-1 (default: 0.95)")
    parser.add_argument("--json", type=Path, metavar="FILE", help="also write the report as JSON")
    parser.add_argument("--strict", action="store_true", help="fail on warnings too")
    options = parser.parse_args(argv)
    if not options.dataset.is_dir():
        parser.error(f"dataset folder not found: {options.dataset}")

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # unusual file names must not crash the report
    report = validate(options.dataset, options)
    print_report(options.dataset, report)

    errors, warnings = report.count("ERROR"), report.count("WARNING")
    passed = errors == 0 and not (options.strict and warnings)
    print(f"\nRESULT: {'PASSED' if passed else 'FAILED'} ({errors} errors, {warnings} warnings)")
    if options.json:
        options.json.write_text(json.dumps({
            "passed": passed, "errors": errors, "warnings": warnings,
            "totals": {key: report.total(key) for key in report.splits["train"]},
            "splits": report.splits, "issues": report.issues,
        }, indent=2), encoding="utf-8")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
